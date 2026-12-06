#pragma once
#include <stdint.h>
#include <stddef.h>
namespace stf {
constexpr uint32_t W=240, H=240, SIZE=W*H*2, TIMEOUT=1500;
inline uint32_t le32(const uint8_t* p){return uint32_t(p[0])|(uint32_t(p[1])<<8)|(uint32_t(p[2])<<16)|(uint32_t(p[3])<<24);}
inline uint16_t le16(const uint8_t* p){return uint16_t(p[0])|(uint16_t(p[1])<<8);}
inline uint32_t crcstep(uint32_t c,uint8_t b){c^=b;for(int i=0;i<8;i++)c=(c>>1)^((c&1)?0xedb88320u:0u);return c;}
enum class Event { None, Frame, Header, CRC, Timeout };
class Receiver {
    uint8_t header_[20]{}, run_[4]{};
    size_t head_ = 0, pos_ = 0, decoded_ = 0;
    uint32_t length_ = 0, crc_ = 0xffffffffu, last_ = 0;
    bool payload_ = false, compact_ = false, invalidRun_ = false;

    void reset() {
        head_ = pos_ = decoded_ = 0;
        payload_ = compact_ = invalidRun_ = false;
        crc_ = 0xffffffffu;
    }

public:
    size_t received() const { return head_ + pos_; }
    bool idle() const { return head_ == 0 && !payload_; }
    uint16_t pixels[W * H]{};
    uint32_t sequence = 0;

    Event tick(uint32_t now) {
        if (!idle() && uint32_t(now - last_) >= TIMEOUT) {
            reset();
            return Event::Timeout;
        }
        return Event::None;
    }

    Event feed(uint8_t byte, uint32_t now) {
        tick(now);
        last_ = now;
        if (payload_) {
            if (compact_) {
                run_[pos_ % sizeof(run_)] = byte;
                if (!invalidRun_ && pos_ % sizeof(run_) == sizeof(run_) - 1) {
                    const size_t count = le16(run_);
                    invalidRun_ = !count || count > W * H - decoded_;
                    if (!invalidRun_) {
                        const uint16_t color = le16(run_ + 2);
                        for (size_t end = decoded_ + count; decoded_ < end; ++decoded_) {
                            pixels[decoded_] = color;
                        }
                    }
                }
            } else if (pos_ % 2 == 0) {
                pixels[pos_ / 2] = byte;
            } else {
                pixels[pos_ / 2] |= uint16_t(byte) << 8;
            }
            crc_ = crcstep(crc_, byte);
            if (++pos_ != length_) return Event::None;
            const bool validSize = !compact_ || (!invalidRun_ && decoded_ == W * H);
            const bool validCrc = (crc_ ^ 0xffffffffu) == le32(header_ + 16);
            reset();
            if (!validSize) return Event::Header;
            return validCrc ? Event::Frame : Event::CRC;
        }
        constexpr char magic[] = "STF1";
        if (head_ < 4) {
            if (byte == uint8_t(magic[head_]) || (head_ == 2 && byte == 'Z')) {
                header_[head_++] = byte;
            } else {
                head_ = 0;
                if (byte == 'S') header_[head_++] = byte;
            }
            return Event::None;
        }
        header_[head_++] = byte;
        if (head_ != sizeof(header_)) return Event::None;
        sequence = le32(header_ + 4);
        compact_ = header_[2] == 'Z';
        length_ = le32(header_ + 12);
        const bool validSize = compact_ ? length_ && length_ < SIZE && length_ % sizeof(run_) == 0
                                        : length_ == SIZE;
        if (le16(header_ + 8) != W || le16(header_ + 10) != H || !validSize) {
            reset();
            return Event::Header;
        }
        payload_ = true;
        return Event::None;
    }
};
}
