//! Battery-backed 32KiB SRAM persistence storing self-describing OmniBuf v1 packets
//! (`proto/polar/v1/save.proto`) inside `agb::save::SaveSlotManager`.

extern crate alloc;

use agb::save::{SaveManager, SaveSlotManager};
use alloc::boxed::Box;
use alloc::vec::Vec;
use polar_core::{
    decode_save_data, encode_save_data, SaveData, BGM_TRACK_COUNT, MAX_SAVE_PACKET_LEN,
};

/// Unique 32-byte save identifier for Polar Wing OmniBuf saves.
const SAVE_MAGIC: [u8; 32] = *b"POLARWNG_OMNIBUF_SAVE_V01_000000";

pub struct Storage {
    slots: Option<SaveSlotManager<()>>,
    /// EWRAM scratch buffer so encoding never eats GBA IWRAM stack.
    encode_buf: Box<[u8; MAX_SAVE_PACKET_LEN]>,
}

impl Storage {
    pub fn init(save_manager: &mut SaveManager) -> Self {
        let slots = save_manager.init_sram::<()>(1, SAVE_MAGIC).ok();
        Self {
            slots,
            encode_buf: Box::new([0u8; MAX_SAVE_PACKET_LEN]),
        }
    }

    pub fn load(&mut self) -> SaveData {
        let Some(slots) = self.slots.as_mut() else {
            return SaveData::default();
        };

        let Ok(raw_packet) = slots.read::<Vec<u8>>(0) else {
            return SaveData::default();
        };

        match decode_save_data(&raw_packet) {
            Some(mut data) if data.version > 0 => {
                data.bgm_track %= BGM_TRACK_COUNT;
                data
            }
            _ => SaveData::default(),
        }
    }

    pub fn save(&mut self, data: &SaveData) {
        let Some(slots) = self.slots.as_mut() else {
            return;
        };
        let Some(len) = encode_save_data(data, &mut self.encode_buf[..]) else {
            return;
        };
        let packet: &[u8] = &self.encode_buf[..len];
        let _ = slots.write(0, &packet, &());
    }
}
