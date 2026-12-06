#include "StellarReceiver/stf_receiver.h"
#include <fstream>
#include <vector>
#include <iterator>
#include <cassert>
#include <cstdio>
int main(int argc,char**argv){assert(argc==2);std::ifstream f(argv[1],std::ios::binary);std::vector<uint8_t> p((std::istreambuf_iterator<char>(f)),{});assert(p.size()==stf::SIZE+20);static stf::Receiver r;uint32_t t=1;unsigned frames=0;auto send=[&](const std::vector<uint8_t>& v){stf::Event e=stf::Event::None;for(auto b:v){e=r.feed(b,t);if(e==stf::Event::Frame)++frames;}return e;};
assert(send(p)==stf::Event::Frame);assert(r.sequence==stf::le32(p.data()+4));for(size_t i=0;i<stf::W*stf::H;i++)assert(r.pixels[i]==stf::le16(p.data()+20+2*i));
auto bad=p;bad.back()^=1;assert(send(bad)==stf::Event::CRC);assert(frames==1);assert(send(p)==stf::Event::Frame);
bad=p;bad[8]=0;std::vector<uint8_t> h(bad.begin(),bad.begin()+20);assert(send(h)==stf::Event::Header);assert(send(p)==stf::Event::Frame);
for(size_t i=0;i<100;i++){r.feed(p[i],t);}t+=stf::TIMEOUT;assert(r.tick(t)==stf::Event::Timeout);assert(send(p)==stf::Event::Frame);
for(auto b:std::vector<uint8_t>{0,1,'S','S','T','F','0'}){r.feed(b,t);}assert(send(p)==stf::Event::Frame);assert(frames==5);puts("OK: RGB565 pixel a pixel; CRC; header; timeout; ressincronizacao; sequencia");}
