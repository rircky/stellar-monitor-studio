#include <Arduino.h>
#include <Arduino_GFX_Library.h>
#include "stf_local_animation.h"
#if !defined(CONFIG_IDF_TARGET_ESP32C3) || !ARDUINO_USB_CDC_ON_BOOT
#error Select ESP32-C3 and enable USB CDC On Boot
#endif

static constexpr uint8_t DISPLAY_ROTATION = 3;
static constexpr size_t LEGACY_USB_BLOCK = 1024;
static constexpr size_t FAST_USB_BLOCK = 8192;
static constexpr size_t MANAGED_USB_BLOCK = 256;
static constexpr uint32_t OFFLINE_TIMEOUT_MS = 5000;
static constexpr uint32_t MANAGED_OFFLINE_TIMEOUT_MS = 15000;
static size_t usbBlock = LEGACY_USB_BLOCK;
static bool fastUsbReady = false;
static Arduino_DataBus *bus = new Arduino_ESP32SPI(2, 10, 6, 7, NOT_A_PIN, FSPI);
static Arduino_GFX *tft = new Arduino_GC9A01(bus, -1, DISPLAY_ROTATION, true);
static stf::Receiver rx;
static stf::SnapshotPartition storage;
static stf::SnapshotStore<stf::SnapshotPartition> snapshots(storage);
static stf::LocalAnimation animation(storage);
static bool playingLocal = false;
static uint32_t animationTick = 0;
static uint32_t animationDuration = 0;
static uint32_t animationFrames = 0;
static constexpr size_t ANIM_BLOCK = 1024;
static uint8_t uploadBytes[ANIM_BLOCK];
static bool uploading = false;
static uint32_t uploadSize = 0;
static uint32_t uploadOffset = 0;
static size_t uploadCount = 0;
static uint32_t uploadLast = 0;
static bool ready = false;
static bool liveFrame = false;
static bool managed = false;
static bool savedFrameShown = false;
static bool savePending = false;
static uint32_t lastFrame = 0;
static uint32_t saveRequested = 0;
static uint32_t savedCrc = 0;

static uint8_t* frameBytes() {
    return reinterpret_cast<uint8_t*>(rx.pixels);
}

static constexpr uint8_t BACKLIGHT_PIN = 3;
static bool startAnimation() {
    if (!animation.available()) return false;
    animation.restart();
    playingLocal = true;
    savedFrameShown = false;
    liveFrame = false;
    animationDuration = 0;
    return true;
}

static void showWaiting() {
    savedFrameShown = snapshots.load(frameBytes()) == stf::SnapshotResult::Ok;
    if (savedFrameShown) {
        uint32_t crc = 0xffffffffu;
        for (size_t i = 0; i < stf::SIZE; ++i) crc = stf::crcstep(crc, frameBytes()[i]);
        savedCrc = crc ^ 0xffffffffu;
        tft->draw16bitRGBBitmap(0, 0, rx.pixels, stf::W, stf::H);
        tft->fillRect(88, 202, 64, 16, 0);
        tft->setTextSize(1);
        tft->setTextColor(0xffff);
        tft->setCursor(99, 206);
        tft->print("OFFLINE");
        return;
    }
    tft->fillScreen(0);
    tft->setTextColor(0xffff);
    tft->setTextSize(2);
    tft->setCursor(36, 105);
    tft->print("STELLAR STF1");
    tft->setTextSize(1);
    tft->setCursor(55, 135);
    tft->print("Aguardando quadro");
}

void setup() {
    fastUsbReady = Serial.setRxBufferSize(FAST_USB_BLOCK * 2) >= FAST_USB_BLOCK;
    if (!fastUsbReady) Serial.setRxBufferSize(LEGACY_USB_BLOCK * 4);
    Serial.begin(115200);
    pinMode(BACKLIGHT_PIN, OUTPUT);
    digitalWrite(BACKLIGHT_PIN, LOW);
    ready = tft->begin();
    if (!ready) {
        Serial.println("ERR DISPLAY_INIT");
        return;
    }
    storage.begin();
    if (!animation.begin() || !startAnimation()) showWaiting();
    digitalWrite(BACKLIGHT_PIN, HIGH);
    Serial.println("READY STF1 240 240 RGB565LE");
}

static void cancelUpload() {
    uploading = false;
    animation.abortUpload();
}

static void uploadByte(uint8_t value) {
    uploadLast = millis();
    uploadBytes[uploadCount++] = value;
    if (!uploadSize) {
        if (uploadCount < 4) return;
        uploadSize = stf::le32(uploadBytes);
        uploadCount = 0;
        if (!animation.prepareUpload(uploadSize)) {
            cancelUpload();
            Serial.println("ANIM ERR STORAGE");
        } else {
            Serial.println("ANIM MORE 0");
        }
        return;
    }
    if (uploadCount < ANIM_BLOCK && uploadOffset + uploadCount < uploadSize) return;
    if (!animation.writeBlock(uploadBytes, uploadCount)) {
        cancelUpload();
        Serial.println("ANIM ERR WRITE");
        return;
    }
    uploadOffset += uploadCount;
    uploadCount = 0;
    if (uploadOffset < uploadSize) {
        Serial.printf("ANIM MORE %lu\n", (unsigned long)uploadOffset);
        return;
    }
    if (animation.commit(frameBytes())) {
        Serial.printf("ANIM SAVED %08lx\n", (unsigned long)animation.fingerprint());
        startAnimation();
    } else {
        Serial.println("ANIM ERR PACKAGE");
    }
    cancelUpload();
}

static void drawLocal(uint32_t now) {
    if (!playingLocal || uploading || !rx.idle() ||
        uint32_t(now - animationTick) < animationDuration) return;
    if (!animation.next(frameBytes(), animationDuration)) {
        playingLocal = false;
        showWaiting();
        return;
    }
    tft->draw16bitRGBBitmap(0, 0, rx.pixels, stf::W, stf::H);
    animationTick = millis();
    ++animationFrames;
}

static bool command(uint8_t value) {
    if (!rx.idle()) return false;
    switch (value) {
        case '?':
            savePending = false;
            usbBlock = LEGACY_USB_BLOCK;
            Serial.println("STF1 OK 240 240 RGB565LE 1024");
            return true;
        case '&':
            managed = true;
            lastFrame = millis();
            savePending = false;
            usbBlock = MANAGED_USB_BLOCK;
            Serial.printf("ANIM MANAGED %lu\n", (unsigned long)usbBlock);
            return true;
        case '=':
            managed = true;
            lastFrame = millis();
            savePending = false;
            usbBlock = LEGACY_USB_BLOCK;
            Serial.println("STF1 COMPACT 1024");
            return true;
        case '~':
            savePending = false;
            usbBlock = fastUsbReady ? FAST_USB_BLOCK : LEGACY_USB_BLOCK;
            Serial.printf("STF1 FAST %lu\n", (unsigned long)usbBlock);
            return true;
        case '!':
            savePending = true;
            saveRequested = millis();
            Serial.println("SAVE STF1 READY");
            return true;
        case '@':
            uploading = true;
            uploadOffset = uploadSize = uploadCount = 0;
            uploadLast = millis();
            savePending = false;
            Serial.println("ANIM READY 1024");
            return true;
        case '^':
            if (animation.available()) {
                if (!playingLocal) {
                    startAnimation();
                    drawLocal(millis());
                }
                if (!playingLocal) {
                    Serial.println("ANIM NONE");
                    return true;
                }
                Serial.printf("ANIM PLAY %08lx\n", (unsigned long)animation.fingerprint());
            } else {
                Serial.println("ANIM NONE");
            }
            return true;
        case '%':
            if (animation.available()) {
                Serial.printf("ANIM STATUS %08lx %lu %u\n", (unsigned long)animation.fingerprint(),
                              (unsigned long)animationFrames, unsigned(playingLocal));
            } else {
                Serial.println("ANIM NONE");
            }
            return true;
        case '#':
            if (savedFrameShown) Serial.printf("SNAPSHOT LOADED %08lx\n", (unsigned long)savedCrc);
            else Serial.println("SNAPSHOT NOT SHOWN");
            return true;
        default:
            return false;
    }
}

static void acceptFrame() {
    if (savePending) {
        savePending = false;
        if (!storage.provision() || snapshots.save(frameBytes()) != stf::SnapshotResult::Ok) {
            Serial.printf("ERR SAVE %lu\n", (unsigned long)rx.sequence);
            return;
        }
    }
    tft->draw16bitRGBBitmap(0, 0, rx.pixels, stf::W, stf::H);
    lastFrame = millis();
    liveFrame = true;
    playingLocal = false;
    savedFrameShown = false;
    Serial.printf("ACK %lu\n", (unsigned long)rx.sequence);
}

void loop() {
    if (!ready) {
        delay(100);
        return;
    }
    const auto now = millis();
    if (uploading && uint32_t(now - uploadLast) >= 5000) {
        cancelUpload();
        Serial.println("ANIM ERR TIMEOUT");
    }
    if (savePending && rx.idle() && uint32_t(now - saveRequested) >= 5000) savePending = false;
    const size_t received = rx.received();
    if (rx.tick(now) == stf::Event::Timeout) {
        savePending = false;
        Serial.printf("ERR TIMEOUT %lu\n", (unsigned long)received);
    }
    for (unsigned i = 0; i < 4096 && Serial.available(); ++i) {
        const int byte = Serial.read();
        if (byte < 0) break;
        if (uploading) {
            uploadByte(uint8_t(byte));
            continue;
        }
        if (command(uint8_t(byte))) continue;
        const auto event = rx.feed(uint8_t(byte), millis());
        if (event == stf::Event::Frame) {
            acceptFrame();
        } else if (event == stf::Event::CRC || event == stf::Event::Header) {
            savePending = false;
            Serial.printf("ERR %s %lu\n", event == stf::Event::CRC ? "CRC" : "HEADER",
                          (unsigned long)rx.sequence);
        } else if (rx.received() && rx.received() % usbBlock == 0) {
            Serial.printf("MORE %lu\n", (unsigned long)rx.received());
        }
    }
    const auto offlineTimeout = managed ? MANAGED_OFFLINE_TIMEOUT_MS : OFFLINE_TIMEOUT_MS;
    if (!uploading && liveFrame && rx.idle() && uint32_t(millis() - lastFrame) >= offlineTimeout) {
        if (!startAnimation()) showWaiting();
        liveFrame = false;
    }
    drawLocal(millis());
    delay(1);
}
