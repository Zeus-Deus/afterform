#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <memory>
#include <string>
#include <vector>

namespace af
{
// The same four data fields as the Unreal and JavaScript descriptors. No executable metadata.
struct Descriptor
{
    std::string id;
    std::int32_t version;
    std::vector<std::string> capabilities, providers;

    bool valid() const
    {
        constexpr const char* known[] = {"contact", "tissue", "guides", "fasteners", "materials", "water"};
        auto token = [](const std::string& s)
        {
            return !s.empty() && s.size() <= 64
                   && s.find_first_not_of("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_.:-")
                          == std::string::npos;
        };
        auto unique = [&](const auto& items)
        {
            for (auto it = items.begin(); it != items.end(); ++it)
                if (!token(*it) || std::find(items.begin(), it, *it) != it)
                    return false;
            return true;
        };
        if (!token(id) || version < 1 || capabilities.empty() || capabilities.size() > 6 || providers.empty()
            || providers.size() > 64 || !unique(capabilities) || !unique(providers))
            return false;
        for (const auto& item : capabilities)
            if (std::find(known, known + 6, item) == known + 6)
                return false;
        return true;
    }
};

struct Provider
{
    virtual ~Provider() = default;
    virtual bool canAdvance(float seconds) const noexcept = 0; // pure preflight, no state changes
    virtual void advance(float seconds) noexcept = 0;         // non-rejecting commit
    virtual void reset() noexcept = 0;
};

// One registry per world. Single-threaded; callbacks cannot change membership or recursively tick.
class Extensions
{
    struct Entry
    {
        Descriptor descriptor;
        std::shared_ptr<Provider> object;
    };
    struct Guard
    {
        bool& busy;
        explicit Guard(bool& flag) : busy(flag) { busy = true; }
        ~Guard() { busy = false; }
    };
    bool busy = false;
    std::vector<Entry> entries;

public:
    Extensions() = default;
    Extensions(const Extensions&) = delete;
    Extensions& operator=(const Extensions&) = delete;
    bool add(Descriptor descriptor, std::shared_ptr<Provider> object)
    {
        if (busy || !object || !descriptor.valid()) return false;
        Guard lock(busy);
        for (const auto& e : entries)
        {
            if (e.object == object || e.descriptor.id == descriptor.id) return false;
            const auto& names = e.descriptor.providers;
            for (const auto& name : descriptor.providers)
                if (std::find(names.begin(), names.end(), name) != names.end()) return false;
        }
        entries.push_back({std::move(descriptor), std::move(object)});
        return true;
    }
    bool remove(const Provider* object)
    {
        if (busy) return false;
        Guard lock(busy);
        for (auto it = entries.begin(); it != entries.end(); ++it)
            if (it->object.get() == object)
            {
                const auto keep = it->object;
                keep->reset();
                entries.erase(it);
                return true;
            }
        return false;
    }
    bool has(const std::string& id) const
    {
        return std::any_of(entries.begin(), entries.end(), [&](const Entry& e) { return e.descriptor.id == id; });
    }
    std::vector<Descriptor> list() const
    {
        std::vector<Descriptor> result;
        for (const auto& e : entries) result.push_back(e.descriptor);
        std::sort(result.begin(), result.end(), [](const auto& a, const auto& b) { return a.id < b.id; });
        return result;
    }
    bool step(float dt) noexcept
    {
        if (busy || !(dt > 0 && dt <= .125f) || !std::isfinite(dt)) return false;
        Guard lock(busy);
        for (const auto& e : entries)
            if (!e.object->canAdvance(dt)) return false;
        for (const auto& e : entries) e.object->advance(dt);
        return true;
    }
    bool reset() noexcept
    {
        if (busy) return false;
        Guard lock(busy);
        for (const auto& e : entries) e.object->reset();
        return true;
    }
};
} // namespace af
