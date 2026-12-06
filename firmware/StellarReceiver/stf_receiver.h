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
    uint8_t header_[20]{}; size_t head_=0, pos_=0; uint32_t crc_=0xffffffffu, last_=0; bool payload_=false;
    void reset(){head_=pos_=0;payload_=false;crc_=0xffffffffu;}
public:
    size_t received() const { return head_ + pos_; }
    bool idle() const { return head_ == 0 && !payload_; }
    uint16_t pixels[W*H]{}; uint32_t sequence=0;
    Event tick(uint32_t now){if((head_||payload_) && uint32_t(now-last_)>=TIMEOUT){reset();return Event::Timeout;}return Event::None;}
    Event feed(uint8_t b,uint32_t now){
        // Caller polls tick even when no bytes arrive.
        tick(now); last_=now;
        if(payload_){
            size_t i=pos_/2; if(pos_%2==0)pixels[i]=b;else pixels[i]|=uint16_t(b)<<8;
            crc_=crcstep(crc_,b); ++pos_;
            if(pos_==SIZE){bool ok=(crc_^0xffffffffu)==le32(header_+16); reset();return ok?Event::Frame:Event::CRC;}
            return Event::None;
        }
        constexpr char magic[]="STF1";
        if(head_<4){if(b==uint8_t(magic[head_]))header_[head_++]=b;else {head_=0;if(b=='S')header_[head_++]=b;}return Event::None;}
        header_[head_++]=b;
        if(head_==20){sequence=le32(header_+4);if(le16(header_+8)!=W||le16(header_+10)!=H||le32(header_+12)!=SIZE){reset();return Event::Header;}payload_=true;}
        return Event::None;
    }
};
}
