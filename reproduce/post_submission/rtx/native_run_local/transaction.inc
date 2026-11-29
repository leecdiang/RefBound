using LoweringRejections = uint64_t (*)();
static LoweringRejections lowering_rejections = nullptr;
using GraphNodes = int (*)();
static GraphNodes graph_nodes = nullptr;

#ifdef HS323_CUPTI
#include "activity_capture.hpp"
#endif

static std::vector<int> tokenize(Context & target, const std::string & text) {
    auto * vocab = llama_model_get_vocab(target.model);
    std::vector<llama_token> ids(text.size() + 4);
    int n = llama_tokenize(vocab, text.data(), int(text.size()), ids.data(), int(ids.size()), true, false);
    need(n > 0, "tokenize");
    return {ids.begin(), ids.begin() + n};
}

static json transaction(Context & target, bool reference, const json & spec, const fs::path & dir) {
    const std::string policy = spec.at("policy");
    need(reference ? (policy == "R-TRACE" || policy == "R-TO")
                   : (policy == "ROW-CROP" || policy == "RUN-LOCAL" || policy == "WHOLE"),
         "fixed transaction policy");
    const auto history = spec.at("history").get<std::vector<int>>();
    const int base = int(history.size());
    const int remaining = spec.at("remaining");
    const bool capture = spec.value("capture", true);
    const auto * vocab = llama_model_get_vocab(target.model);
    const auto is_eog = [&](int token) { return llama_vocab_is_eog(vocab, token); };
    need(base > 0 && base < 1024 && remaining >= 1 && remaining <= 128, "fixed transaction bounds");
    if (set_lowering) set_lowering(0);
    target.reset(reference ? 1 : 2);

    struct ReferencePrefix {
        std::vector<int> history;
        std::vector<float> ingress;
        std::vector<uint8_t> kv;
    };
    static ReferencePrefix prefix;
    const bool cache_reference = reference && spec.value("reuse_reference_prefix", false);
    int prefetched = 0;
    std::vector<float> ingress;
    if (cache_reference && !prefix.history.empty() && prefix.history.size() <= history.size() &&
        std::equal(prefix.history.begin(), prefix.history.end(), history.begin())) {
        need(llama_state_seq_set_data(target.c, prefix.kv.data(), prefix.kv.size(), 0) == prefix.kv.size(),
             "restore independent scalar prefix");
        prefetched = int(prefix.history.size());
        ingress = prefix.ingress;
    }
    for (int pos = prefetched; pos < base;) {
        const int width = std::min(reference ? 1 : 32, base - pos);
        target.call({history.begin() + pos, history.begin() + pos + width},
                    pos, false, "prefix", pos + width == base);
        pos += width;
    }
    if (prefetched != base) {
        ingress = std::move(target.own(1, false)[0]);
        if (cache_reference) {
            prefix.history = history;
            prefix.ingress = ingress;
            prefix.kv.resize(llama_state_seq_get_size(target.c, 0));
            need(llama_state_seq_get_data(target.c, prefix.kv.data(), prefix.kv.size(), 0) == prefix.kv.size(),
                 "snapshot independent scalar prefix");
        }
    }
    const int seed = greedy(ingress);
    const auto snapshot = [&](const char * name, int pending, int keep) {
        auto bytes = canonical(target.c, pending, keep);
        std::ofstream file(dir / (std::string(name) + ".kv"), std::ios::binary);
        file.write(reinterpret_cast<const char *>(bytes.data()), bytes.size());
        need(bool(file), "active KV write");
        return digest(bytes.data(), bytes.size());
    };
    const auto write_score = [&](const char * name, const std::vector<std::vector<float>> & scores) {
        std::ofstream file(dir / (std::string(name) + ".f32"), std::ios::binary);
        for (const auto & row : scores) {
            file.write(reinterpret_cast<const char *>(row.data()), row.size() * sizeof(float));
        }
        need(bool(file), "complete score write");
    };
    if (policy == "R-TO") {
        json result = {{"seed", seed}, {"base", base}, {"eog_seed", is_eog(seed)}, {"scalar_prefetched", prefetched}};
        std::vector<int> next;
        for (int pos = base, pending = seed; pos < base + remaining && !is_eog(pending) && pos < 1024; ++pos) {
            target.call({pending}, pos, false, "autonomous");
            pending = greedy(target.own(1, false)[0]);
            next.push_back(pending);
        }
        result["decisions"] = next;
        return result;
    }

    need(seed == spec.at("seed").get<int>() && !is_eog(seed), "frozen pending seed");
    const auto proposals = spec.at("proposals").get<std::vector<int>>();
    need(proposals.size() <= 3 && int(proposals.size()) < remaining, "known proposal bounds");
    for (size_t i = 0; i < proposals.size(); ++i) {
        const int token = proposals[i];
        need(token >= 0 && token < target.vocab && (!is_eog(token) || i + 1 == proposals.size()),
             "known proposal legality");
    }
    std::vector<int> inputs{seed};
    inputs.insert(inputs.end(), proposals.begin(), proposals.end());
    const int q = int(inputs.size());
    need(base + q <= 1024, "verify capacity");

    json states = json::object();
    if (capture) {
        states["ingress"] = snapshot("ingress", seed, base);
        write_score("ingress", {ingress});
    }
    std::vector<int> extents;
    std::vector<int> planned_widths;
    for (int pos = base; pos < base + q; ++pos) {
        const int extent = 256 * (pos / 256 + 1);
        if (extents.empty() || extents.back() != extent) planned_widths.push_back(0);
        ++planned_widths.back();
        extents.push_back(extent);
    }
    if (set_lowering) set_lowering(policy == "RUN-LOCAL");
    uint64_t before[6] = {}, after[6] = {};
    if (pack4_audit) pack4_audit(before);
    const auto guard_before = lowering_rejections ? lowering_rejections() : 0;
    const int calls_before = target.calls;
    std::vector<int> nodes;
    nodes.reserve(planned_widths.size());
#ifdef HS323_CUPTI
    hs_capture::Scope transaction_scope("phase", "verify-through-commit");
#endif
    const auto start = Clock::now();
    std::vector<std::vector<float>> scores;
    int offset = 0;
    const auto submit = [&](int width) {
#ifdef HS323_CUPTI
        hs_capture::Scope forward("forward", "target_verify_s",
                                  {{"label", "fixed-verify"}, {"width", width}});
#endif
        target.call({inputs.begin() + offset, inputs.begin() + offset + width},
                    base + offset, true, "verify");
        for (auto & score : target.own(width, true)) {
            scores.push_back(std::move(score));
        }
        if (graph_nodes) nodes.push_back(graph_nodes());
        offset += width;
    };
    if (reference) {
        for (int i = 0; i < q; ++i) submit(1);
    } else if (policy == "WHOLE") {
        for (int width : planned_widths) submit(width);
    } else {
        submit(q);
    }
    std::vector<int> predictions;
    for (const auto & row : scores) predictions.push_back(greedy(row));
    const auto selected = select_cycle(proposals, predictions, base, remaining, is_eog);
    const int pending = selected.emitted.back();
    if (capture) {
        states["temporary"] = snapshot("temporary", -1, base + q);
        write_score("verify", scores);
    }
    target.trim(selected.keep);
    llama_synchronize(target.c);
    const auto stopped = Clock::now();
    const int calls = target.calls - calls_before;
    const auto observed_extents = target.physical_extents;
    if (pack4_audit) pack4_audit(after);
    const auto lowering_rejects = lowering_rejections ? lowering_rejections() - guard_before : 0;
    json guard;
    if (spec.value("guard_probe", false)) {
        need(!reference && policy == "RUN-LOCAL" && base == 253 && selected.keep == 255 &&
             !selected.done && proposals.size() == 3, "guard fixture geometry");
        const std::vector<int> next = {pending, proposals[0], proposals[0], proposals[0]};
        const auto call_probe = [&](int lowering) {
            set_lowering(lowering);
            const auto n0 = target.graph_identity_counts[2];
            const auto g0 = lowering_rejections();
            const auto reuse0 = llama_perf_context(target.c).n_reused;
            target.call(next, selected.keep, true, "guard");
            auto record = json{{"extents", target.physical_extents},
                {"extent_rejected", target.graph_identity_counts[2] - n0},
                {"lowering_rejected", lowering_rejections() - g0},
                {"reused", llama_perf_context(target.c).n_reused - reuse0},
                {"nodes", graph_nodes()}};
            target.trim(selected.keep);
            return record;
        };
        guard = {{"changed_extent", call_probe(1)}, {"same", call_probe(1)}, {"changed_policy", call_probe(0)}};
    }
    if (set_lowering) set_lowering(0);
    if (capture) {
        states["commit"] = snapshot("commit", pending, selected.keep);
        if (!selected.done && selected.keep < 1024) {
            target.call({pending}, selected.keep, false, "own-successor");
            auto successor = target.own(1, false);
            write_score("successor", successor);
            states["successor"] = snapshot("successor", greedy(successor[0]), selected.keep + 1);
        }
    }
    std::vector<uint64_t> dispatch;
    for (int i = 0; i < 6; ++i) dispatch.push_back(after[i] - before[i]);
    return {{"policy", policy}, {"base", base}, {"seed", seed}, {"planned_extents", extents},
            {"last_call_extents", observed_extents}, {"planned_widths", planned_widths},
            {"calls", calls}, {"q", q}, {"graph_nodes", nodes}, {"guard_probe", guard}, {"pack4", dispatch}, {"lowering_guard_rejects", lowering_rejects},
            {"predictions", predictions}, {"accepted", selected.accepted}, {"branch", selected.branch},
            {"emitted", selected.emitted}, {"frontier_row", selected.frontier}, {"keep", selected.keep},
            {"pending", pending}, {"stopped", selected.done}, {"states", states}, {"capture", capture}, {"scalar_prefetched", prefetched},
            {"transaction_ms", capture ? json(nullptr) : json(1000 * elapsed(start, stopped))}};
}
