#pragma once
#include "stf_snapshot.h"
#include <esp_partition.h>
#include <string.h>

namespace stf {
class SnapshotPartition {
public:
    void begin() {
        partition_ = esp_partition_find_first(
            ESP_PARTITION_TYPE_DATA, ESP_PARTITION_SUBTYPE_DATA_SPIFFS, "spiffs");
        if (!partition_ || partition_->encrypted || partition_->size < usedSize) {
            partition_ = nullptr;
            return;
        }
        uint8_t marker[sizeof(owner)];
        owned_ = esp_partition_read(partition_, 0, marker, sizeof(marker)) == ESP_OK &&
                 memcmp(marker, owner, sizeof(marker)) == 0;
    }

    bool provision() {
        if (owned_) return true;
        if (!partition_) return false;

        // Acquire only a completely erased partition. Never format a filesystem.
        uint8_t buffer[256];
        for (size_t i = 0; i < partition_->size; i += sizeof(buffer)) {
            if (esp_partition_read(partition_, i, buffer, sizeof(buffer)) != ESP_OK) return false;
            for (uint8_t value : buffer) {
                if (value != 0xff) return false;
            }
        }
        uint8_t marker[sizeof(owner)];
        owned_ = esp_partition_write(partition_, 0, owner, sizeof(owner)) == ESP_OK &&
                 esp_partition_read(partition_, 0, marker, sizeof(marker)) == ESP_OK &&
                 memcmp(marker, owner, sizeof(owner)) == 0;
        return owned_;
    }

    bool read(size_t offset, uint8_t* dest, size_t size) {
        return validRange(offset, size) &&
               esp_partition_read(partition_, SNAPSHOT_SECTOR + offset, dest, size) == ESP_OK;
    }

    bool write(size_t offset, const uint8_t* data, size_t size) {
        return validRange(offset, size) &&
               esp_partition_write(partition_, SNAPSHOT_SECTOR + offset, data, size) == ESP_OK;
    }

    bool erase(size_t offset, size_t size) {
        return validRange(offset, size) &&
               esp_partition_erase_range(partition_, SNAPSHOT_SECTOR + offset, size) == ESP_OK;
    }

    bool readAnimation(size_t offset, uint8_t* dest, size_t size) {
        return animationRange(offset, size) &&
               esp_partition_read(partition_, usedSize + offset, dest, size) == ESP_OK;
    }

    bool writeAnimation(size_t offset, const uint8_t* data, size_t size) {
        return animationRange(offset, size) &&
               esp_partition_write(partition_, usedSize + offset, data, size) == ESP_OK;
    }

    bool eraseAnimation(size_t offset) {
        return animationRange(offset, SNAPSHOT_SECTOR) &&
               esp_partition_erase_range(partition_, usedSize + offset, SNAPSHOT_SECTOR) == ESP_OK;
    }

private:
    static constexpr uint8_t owner[] = {'S','T','E','L','L','A','R','-','S','N','A','P',1,0,0,0};
    static constexpr size_t usedSize = SNAPSHOT_SECTOR + 2 * SNAPSHOT_SLOT;
    const esp_partition_t* partition_ = nullptr;
    bool owned_ = false;

    bool animationRange(size_t offset, size_t size) const {
        constexpr size_t limit = 292 * SNAPSHOT_SECTOR;
        return owned_ && partition_->size >= usedSize + limit && offset <= limit && size <= limit - offset;
    }

    bool validRange(size_t offset, size_t size) const {
        return owned_ && offset <= 2 * SNAPSHOT_SLOT && size <= 2 * SNAPSHOT_SLOT - offset;
    }
};
}  // namespace stf
