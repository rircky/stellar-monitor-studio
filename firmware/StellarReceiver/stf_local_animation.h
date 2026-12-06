#pragma once
#include "stf_animation.h"
#include "stf_partition.h"

namespace stf {

class LocalAnimation {
    struct Slot {
        size_t offset = 0;
        uint32_t generation = 0;
        uint32_t size = 0;
    };

    struct Source {
        SnapshotPartition& store;
        size_t slotOffset;
        bool read(size_t offset, uint8_t* bytes, size_t size) {
            return store.readAnimation(slotOffset + 16 + offset, bytes, size);
        }
    };

public:
    explicit LocalAnimation(SnapshotPartition& storage)
        : storage_(storage), source_{storage, 0}, decoder_(source_) {}

    bool begin() {
        Slot a = readSlot(0), b = readSlot(ANIMATION_SLOT_SIZE);
        const uint32_t difference = b.generation - a.generation;
        if (b.size && (!a.size || (difference != 0 && difference < 0x80000000u))) {
            return select(b) || select(a);
        }
        return select(a) || select(b);
    }

    bool available() const { return selected_.size != 0; }
    uint32_t fingerprint() const { return fingerprint_; }

    void restart() { decoder_.rewind(); }

    bool next(uint8_t* rgb565, uint32_t& ms) {
        if (!available()) return false;
        if (!decoder_.remaining()) decoder_.rewind();
        if (!decoder_.next(rgb565, SIZE, ms)) {
            selected_ = {};
            return false;
        }
        const size_t width = decoder_.width();
        if (width < W) {
            // Expanding from the end keeps the smaller source frame intact.
            auto* pixels = reinterpret_cast<uint16_t*>(rgb565);
            const size_t scale = W / width;
            for (size_t y = H; y-- > 0;) {
                for (size_t x = W; x-- > 0;) {
                    pixels[y * W + x] = pixels[(y / scale) * width + x / scale];
                }
            }
        }
        return true;
    }

    bool prepareUpload(uint32_t size) {
        if (size < ANIMATION_HEADER || size > ANIMATION_CAPACITY || !storage_.provision()) return false;
        const size_t offset = available() && selected_.offset == 0 ? ANIMATION_SLOT_SIZE : 0;
        const uint32_t generation = available() ? selected_.generation + 1 : 1;
        target_.offset = offset;
        target_.generation = generation;
        target_.size = size;
        written_ = 0;
        erased_ = 0;
        return true;
    }

    bool writeBlock(const uint8_t* data, size_t count) {
        if (!target_.size || count > target_.size - written_) return false;
        const size_t end = 16 + written_ + count;
        while (erased_ < end) {
            if (!storage_.eraseAnimation(target_.offset + erased_)) return false;
            erased_ += SNAPSHOT_SECTOR;
        }
        if (!storage_.writeAnimation(target_.offset + 16 + written_, data, count)) return false;
        written_ += count;
        return true;
    }

    bool commit(uint8_t* scratch) {
        if (!target_.size || written_ != target_.size) return false;
        Source candidate{storage_, target_.offset};
        AnimationDecoder<Source> reader(candidate);
        if (!reader.open(target_.size)) return false;
        uint32_t duration;
        while (reader.remaining()) {
            if (!reader.next(scratch, SIZE, duration)) return false;
        }
        uint8_t header[16] = {'A','S','L','1'};
        put(header + 4, target_.generation);
        put(header + 8, target_.size);
        put(header + 12, headerCrc(header));
        if (!storage_.writeAnimation(target_.offset, header, sizeof(header))) return false;
        Slot committed = readSlot(target_.offset);
        target_ = {};
        return select(committed);
    }

    void abortUpload() { target_ = {}; }

private:
    SnapshotPartition& storage_;
    Source source_;
    AnimationDecoder<Source> decoder_;
    Slot selected_, target_;
    size_t written_ = 0;
    size_t erased_ = 0;
    uint32_t fingerprint_ = 0;

    static void put(uint8_t* data, uint32_t value) {
        for (unsigned i = 0; i < 4; ++i) data[i] = uint8_t(value >> (8 * i));
    }

    static uint32_t headerCrc(const uint8_t* data) {
        uint32_t crc = 0xffffffffu;
        for (size_t i = 0; i < 12; ++i) crc = crcstep(crc, data[i]);
        return crc ^ 0xffffffffu;
    }

    Slot readSlot(size_t offset) {
        uint8_t header[16];
        if (!storage_.readAnimation(offset, header, sizeof(header)) ||
            header[0] != 'A' || header[1] != 'S' || header[2] != 'L' || header[3] != '1' ||
            headerCrc(header) != le32(header + 12)) return {};
        Slot slot;
        slot.offset = offset;
        slot.generation = le32(header + 4);
        slot.size = le32(header + 8);
        return slot.size >= ANIMATION_HEADER && slot.size <= ANIMATION_CAPACITY ? slot : Slot{};
    }

    bool select(Slot slot) {
        if (!slot.size) return false;
        const auto priorOffset = source_.slotOffset;
        source_.slotOffset = slot.offset;
        uint8_t crc[4];
        if (!source_.read(16, crc, sizeof(crc)) || !decoder_.open(slot.size)) {
            source_.slotOffset = priorOffset;
            if (available()) decoder_.open(selected_.size);
            return false;
        }
        selected_ = slot;
        fingerprint_ = le32(crc);
        return true;
    }
};

}  // namespace stf
