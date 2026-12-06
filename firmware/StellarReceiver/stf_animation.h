#pragma once
#include "stf_snapshot.h"

namespace stf {

constexpr size_t ANIMATION_SLOT_SIZE = 146 * SNAPSHOT_SECTOR;
constexpr size_t ANIMATION_CAPACITY = ANIMATION_SLOT_SIZE - 16;
constexpr size_t ANIMATION_HEADER = 20;
constexpr size_t ANIMATION_FRAME = 12;

// Storage exposes read(offset, destination, size). Each decoder instance reads
// an immutable package; pixels are emitted one frame at a time in RGB565LE.
template <class Storage>
class AnimationDecoder {
public:
    explicit AnimationDecoder(Storage& storage) : storage_(storage) {}

    bool open(size_t size) {
        remaining_ = frameCount_ = 0;
        uint8_t header[ANIMATION_HEADER];
        if (size < sizeof(header) || size > ANIMATION_CAPACITY ||
            !storage_.read(0, header, sizeof(header))) return false;
        if (header[0] != 'S' || header[1] != 'A' || header[2] != 'N' || header[3] != '1') return false;
        const uint16_t width = le16(header + 4);
        if (width != le16(header + 6) || (width != 60 && width != 80 && width != 120 && width != 240)) {
            return false;
        }
        const auto frames = le32(header + 8);
        const size_t payload = le32(header + 12);
        if (payload != size - sizeof(header) || frames == 0 || frames > payload / ANIMATION_FRAME) return false;
        uint32_t crc = 0xffffffffu;
        uint8_t chunk[256];
        for (size_t offset = sizeof(header); offset < size;) {
            const size_t length = smaller(size - offset, sizeof(chunk));
            if (!storage_.read(offset, chunk, length)) return false;
            for (size_t i = 0; i < length; ++i) crc = crcstep(crc, chunk[i]);
            offset += length;
        }
        if ((crc ^ 0xffffffffu) != le32(header + 16)) return false;
        size_ = size;
        width_ = width;
        frameCount_ = frames;
        rewind();
        return true;
    }

    void rewind() {
        offset_ = ANIMATION_HEADER;
        remaining_ = frameCount_;
    }

    uint16_t width() const { return width_; }
    uint32_t remaining() const { return remaining_; }

    bool next(uint8_t* pixels, size_t capacity, uint32_t& duration) {
        uint8_t header[ANIMATION_FRAME];
        const size_t frameBytes = size_t(width_) * width_ * 2;
        if (!remaining_ || capacity < frameBytes || size_ - offset_ < sizeof(header) ||
            !storage_.read(offset_, header, sizeof(header))) return false;
        const size_t length = le32(header + 8);
        const uint32_t milliseconds = le32(header);
        size_t start = offset_ + sizeof(header);
        if (!milliseconds || length > size_ - start ||
            (remaining_ == 1 && length != size_ - start)) return false;
        if (header[4] == 0) {
            if (length != frameBytes || !storage_.read(start, pixels, length)) return false;
        } else if (header[4] != 1 || !expand(start, length, pixels, frameBytes)) {
            return false;
        }
        duration = milliseconds;
        offset_ = start + length;
        --remaining_;
        return true;
    }

private:
    Storage& storage_;
    size_t size_ = 0;
    size_t offset_ = ANIMATION_HEADER;
    uint16_t width_ = 0;
    uint32_t frameCount_ = 0;
    uint32_t remaining_ = 0;

    static size_t smaller(size_t a, size_t b) { return a < b ? a : b; }

    bool expand(size_t offset, size_t length, uint8_t* pixels, size_t frameBytes) {
        if (length == 0 || length % 4) return false;
        uint8_t chunk[256];
        size_t output = 0;
        while (length) {
            const size_t count = smaller(length, sizeof(chunk));
            if (!storage_.read(offset, chunk, count)) return false;
            for (size_t i = 0; i < count; i += 4) {
                const size_t repetitions = le16(chunk + i);
                if (!repetitions || repetitions > (frameBytes - output) / 2) return false;
                for (size_t n = 0; n < repetitions; ++n) {
                    pixels[output++] = chunk[i + 2];
                    pixels[output++] = chunk[i + 3];
                }
            }
            offset += count;
            length -= count;
        }
        return output == frameBytes;
    }
};

}  // namespace stf
