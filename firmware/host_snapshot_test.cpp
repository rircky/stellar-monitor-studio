#include "StellarReceiver/stf_snapshot.h"

#include <algorithm>
#include <cassert>
#include <cstdio>
#include <vector>

struct Flash {
    std::vector<uint8_t> data = std::vector<uint8_t>(2 * stf::SNAPSHOT_SLOT, 0xff);
    size_t writeBudget = SIZE_MAX;
    bool failRead = false;
    bool failErase = false;

    bool read(size_t offset, uint8_t* dest, size_t count) {
        if (failRead) return false;
        assert(offset + count <= data.size());
        std::copy_n(data.data() + offset, count, dest);
        return true;
    }

    bool write(size_t offset, const uint8_t* source, size_t count) {
        assert(offset + count <= data.size());
        const size_t limit = std::min(count, writeBudget);
        for (size_t i = 0; i < limit; ++i) data[offset + i] &= source[i];
        writeBudget -= limit;
        return count == limit;
    }

    bool erase(size_t offset, size_t count) {
        assert(offset % stf::SNAPSHOT_SECTOR == 0 && count % stf::SNAPSHOT_SECTOR == 0);
        assert(offset + count <= data.size());
        const size_t limit = failErase ? count / 2 : count;
        std::fill_n(data.data() + offset, limit, 0xff);
        return !failErase;
    }
};

int main() {
    using stf::SnapshotResult;
    Flash base;
    stf::SnapshotStore<Flash> store(base);
    std::vector<uint8_t> first(stf::SIZE, 0x11), second(stf::SIZE, 0x22), recovered(stf::SIZE);
    assert(store.load(recovered.data()) == SnapshotResult::Empty);
    assert(store.save(first.data()) == SnapshotResult::Ok);

    for (size_t budget : {size_t(0), size_t(stf::SIZE / 2), size_t(stf::SIZE), stf::SIZE + stf::SNAPSHOT_HEADER - 1}) {
        Flash interrupted = base;
        interrupted.writeBudget = budget;
        stf::SnapshotStore<Flash> writer(interrupted);
        assert(writer.save(second.data()) == SnapshotResult::IoError);
        stf::SnapshotStore<Flash> afterRestart(interrupted);
        assert(afterRestart.load(recovered.data()) == SnapshotResult::Ok);
        assert(recovered == first);
    }

    assert(store.save(second.data()) == SnapshotResult::Ok);
    assert(store.load(recovered.data()) == SnapshotResult::Ok && recovered == second);
    Flash erased = base;
    erased.failErase = true;
    stf::SnapshotStore<Flash> partialErase(erased);
    assert(partialErase.save(first.data()) == SnapshotResult::IoError);
    assert(partialErase.load(recovered.data()) == SnapshotResult::Ok && recovered == second);
    base.data[stf::SNAPSHOT_SLOT + stf::SNAPSHOT_HEADER + 17] ^= 1;
    assert(store.load(recovered.data()) == SnapshotResult::Ok && recovered == first);
    base.failRead = true;
    const auto unchanged = base.data;
    assert(store.save(second.data()) == SnapshotResult::IoError && base.data == unchanged);
    puts("OK: seleção da cópia válida, gravação e apagamento interrompidos, CRC e falha de leitura.");
}
