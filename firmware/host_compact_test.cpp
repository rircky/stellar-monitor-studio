#include "StellarReceiver/stf_receiver.h"

#include <cassert>
#include <fstream>
#include <iterator>
#include <vector>

static std::vector<uint8_t> read(const char* path) {
    std::ifstream file(path, std::ios::binary);
    return {std::istreambuf_iterator<char>(file), std::istreambuf_iterator<char>()};
}

int main(int argc, const char** argv) {
    assert(argc == 3);
    const auto raw = read(argv[1]);
    auto compact = read(argv[2]);
    stf::Receiver receiver;
    uint32_t tick = 10;
    auto send = [&](const std::vector<uint8_t>& packet) {
        stf::Event event = stf::Event::None;
        for (const auto byte : packet) event = receiver.feed(byte, tick++);
        return event;
    };
    assert(raw.size() == stf::SIZE + 20 && compact.size() < raw.size());
    assert(send(compact) == stf::Event::Frame);
    assert(receiver.sequence == stf::le32(raw.data() + 4));
    for (size_t i = 0; i < stf::W * stf::H; ++i) {
        assert(receiver.pixels[i] == stf::le16(raw.data() + 20 + 2 * i));
    }
    compact.back() ^= 1;
    assert(send(compact) == stf::Event::CRC);
    compact.back() ^= 1;
    compact[20] = compact[21] = 0;
    assert(send(compact) == stf::Event::Header);
    assert(receiver.idle());
    assert(send(raw) == stf::Event::Frame);
}
