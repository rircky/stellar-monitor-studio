#include "StellarReceiver/stf_animation.h"
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <fstream>
#include <iterator>
#include <vector>

struct Package {
    std::vector<uint8_t> bytes;
    bool read(size_t offset, uint8_t* output, size_t size) {
        if (offset > bytes.size() || size > bytes.size() - offset) return false;
        std::copy_n(bytes.data() + offset, size, output);
        return true;
    }
};

int main(int argc, char** argv) {
    assert(argc == 3);
    std::ifstream file(argv[1], std::ios::binary);
    std::ifstream expectedFile(argv[2], std::ios::binary);
    Package package{std::vector<uint8_t>((std::istreambuf_iterator<char>(file)), {})};
    std::vector<uint8_t> expected((std::istreambuf_iterator<char>(expectedFile)), {});
    std::vector<uint8_t> pixels(stf::SIZE);
    stf::AnimationDecoder<Package> decoder(package);
    assert(decoder.open(package.bytes.size()));
    size_t offset = 0;
    size_t frameBytes = size_t(decoder.width()) * decoder.width() * 2;
    uint32_t duration = 0;
    uint32_t frames = decoder.remaining();
    while (decoder.remaining()) {
        uint32_t milliseconds;
        assert(decoder.next(pixels.data(), pixels.size(), milliseconds));
        assert(offset + frameBytes <= expected.size());
        assert(std::equal(pixels.begin(), pixels.begin() + frameBytes, expected.begin() + offset));
        offset += frameBytes;
        duration += milliseconds;
    }
    assert(offset == expected.size());
    decoder.rewind();
    assert(decoder.remaining() == frames);
    package.bytes.back() ^= 1;
    assert(!decoder.open(package.bytes.size()));
    uint32_t invalid;
    assert(!decoder.next(pixels.data(), pixels.size(), invalid));
    std::printf("OK: %lu quadros, %lu ms; pixels conferidos; CRC incorreto recusado.\n",
                (unsigned long)frames, (unsigned long)duration);
}
