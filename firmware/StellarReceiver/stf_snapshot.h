#pragma once
#include "stf_receiver.h"

namespace stf {

constexpr size_t SNAPSHOT_HEADER = 16;
constexpr size_t SNAPSHOT_SECTOR = 4096;
constexpr size_t SNAPSHOT_READ_CHUNK = 256;
static_assert(SIZE % SNAPSHOT_READ_CHUNK == 0, "snapshot read chunks must cover the frame exactly");
constexpr size_t SNAPSHOT_SLOT =
    ((SNAPSHOT_HEADER + SIZE + SNAPSHOT_SECTOR - 1) / SNAPSHOT_SECTOR) * SNAPSHOT_SECTOR;

enum class SnapshotResult { Ok, Empty, IoError };

// Storage offsets are relative to a dedicated region. The adapter must
// provide read, write and erase operations that return false on I/O failure.
template <class Storage>
class SnapshotStore {
public:
    explicit SnapshotStore(Storage& storage) : storage_(storage) {}

    SnapshotResult load(uint8_t* frame) {
        Slot newest{};
        auto result = findNewest(newest);
        if (result != SnapshotResult::Ok) return result;
        return storage_.read(newest.offset + SNAPSHOT_HEADER, frame, SIZE)
            ? SnapshotResult::Ok : SnapshotResult::IoError;
    }

    SnapshotResult save(const uint8_t* frame) {
        Slot newest{};
        auto result = findNewest(newest);
        if (result == SnapshotResult::IoError) return result;
        const bool empty = result == SnapshotResult::Empty;
        const size_t offset = empty || newest.offset == SNAPSHOT_SLOT ? 0 : SNAPSHOT_SLOT;
        const uint32_t generation = empty ? 1 : newest.generation + 1;

        uint8_t header[SNAPSHOT_HEADER] = {'S', 'N', 'P', '1'};
        put32(header + 4, generation);
        put32(header + 8, SIZE);
        uint32_t crc = update(0xffffffffu, header, 12);
        put32(header + 12, update(crc, frame, SIZE) ^ 0xffffffffu);

        // Keep the active slot intact. Publish the new record only after its
        // payload has been written and read back successfully.
        if (!storage_.erase(offset, SNAPSHOT_SLOT) ||
            !storage_.write(offset + sizeof(header), frame, SIZE) ||
            checkPayload(offset, header) != SnapshotResult::Ok ||
            !storage_.write(offset, header, sizeof(header))) {
            return SnapshotResult::IoError;
        }
        Slot committed{};
        return inspect(offset, committed) == SnapshotResult::Ok
            ? SnapshotResult::Ok : SnapshotResult::IoError;
    }

private:
    struct Slot {
        size_t offset;
        uint32_t generation;
    };
    Storage& storage_;

    static void put32(uint8_t* data, uint32_t value) {
        for (size_t i = 0; i < 4; ++i) data[i] = uint8_t(value >> (i * 8));
    }

    static uint32_t update(uint32_t crc, const uint8_t* data, size_t size) {
        for (size_t i = 0; i < size; ++i) crc = crcstep(crc, data[i]);
        return crc;
    }

    SnapshotResult checkPayload(size_t offset, const uint8_t* header) {
        uint8_t buffer[SNAPSHOT_READ_CHUNK];
        uint32_t crc = update(0xffffffffu, header, 12);
        for (size_t read = 0; read < SIZE; read += sizeof(buffer)) {
            if (!storage_.read(offset + SNAPSHOT_HEADER + read, buffer, sizeof(buffer))) {
                return SnapshotResult::IoError;
            }
            crc = update(crc, buffer, sizeof(buffer));
        }
        return (crc ^ 0xffffffffu) == le32(header + 12)
            ? SnapshotResult::Ok : SnapshotResult::Empty;
    }

    SnapshotResult inspect(size_t offset, Slot& slot) {
        uint8_t header[SNAPSHOT_HEADER];
        if (!storage_.read(offset, header, sizeof(header))) return SnapshotResult::IoError;
        if (header[0] != 'S' || header[1] != 'N' || header[2] != 'P' || header[3] != '1' ||
            le32(header + 8) != SIZE) {
            return SnapshotResult::Empty;
        }
        slot = {offset, le32(header + 4)};
        return checkPayload(offset, header);
    }

    SnapshotResult findNewest(Slot& newest) {
        Slot first{}, second{};
        const auto a = inspect(0, first);
        const auto b = inspect(SNAPSHOT_SLOT, second);
        if (a == SnapshotResult::IoError || b == SnapshotResult::IoError) return SnapshotResult::IoError;
        if (a == SnapshotResult::Empty && b == SnapshotResult::Empty) return SnapshotResult::Empty;
        const uint32_t delta = second.generation - first.generation;
        newest = b == SnapshotResult::Ok &&
                         (a == SnapshotResult::Empty || (delta != 0 && delta < 0x80000000u))
            ? second : first;
        return SnapshotResult::Ok;
    }
};

}  // namespace stf
