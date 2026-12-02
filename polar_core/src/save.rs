//! Persistent SRAM save structures matching `proto/polar/v1/save.proto`.

use crate::types::{Chapter, Difficulty, BGM_TRACK_COUNT, NUM_CHAPTERS};

pub const SAVE_SCHEMA_VERSION: u8 = 1;

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct ChapterRecord {
    pub best_score: u32,
    pub best_chain: u16,
    /// `0 = none, 1 = C, 2 = B, 3 = A, 4 = S`.
    pub best_rank: u8,
    pub cleared: bool,
}

impl ChapterRecord {
    pub const EMPTY: Self = Self {
        best_score: 0,
        best_chain: 0,
        best_rank: 0,
        cleared: false,
    };
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct SaveData {
    pub version: u8,
    pub high_score: u32,
    pub best_chain: u16,
    pub total_runs: u32,
    pub total_kills: u32,
    pub total_absorbed: u32,
    /// Highest unlocked chapter index (`0..=2`).
    pub unlocked_chapter: u8,
    pub difficulty: u8,
    pub bgm_track: u8,
    pub bgm_muted: bool,
    pub sfx_muted: bool,
    pub chapters: [ChapterRecord; NUM_CHAPTERS],
}

impl Default for SaveData {
    fn default() -> Self {
        Self {
            version: SAVE_SCHEMA_VERSION,
            high_score: 0,
            best_chain: 0,
            total_runs: 0,
            total_kills: 0,
            total_absorbed: 0,
            unlocked_chapter: 0,
            difficulty: Difficulty::Normal as u8,
            bgm_track: 0,
            bgm_muted: false,
            sfx_muted: false,
            chapters: [ChapterRecord::EMPTY; NUM_CHAPTERS],
        }
    }
}

impl SaveData {
    pub fn record_chapter_clear(
        &mut self,
        chapter: Chapter,
        chapter_score: u32,
        total_score: u32,
        max_chain: u16,
        rank: u8,
    ) {
        let idx = chapter.as_u8() as usize;
        if idx < NUM_CHAPTERS {
            let rec = &mut self.chapters[idx];
            rec.cleared = true;
            if chapter_score > rec.best_score {
                rec.best_score = chapter_score;
            }
            if max_chain > rec.best_chain {
                rec.best_chain = max_chain;
            }
            if rank > rec.best_rank {
                rec.best_rank = rank;
            }
        }
        let next_unlock = (chapter.as_u8() + 1).min((NUM_CHAPTERS - 1) as u8);
        if next_unlock > self.unlocked_chapter {
            self.unlocked_chapter = next_unlock;
        }
        if total_score > self.high_score {
            self.high_score = total_score;
        }
        if max_chain > self.best_chain {
            self.best_chain = max_chain;
        }
    }

    pub fn record_run_end(&mut self, total_score: u32, max_chain: u16, kills: u32, absorbed: u32) {
        self.total_runs = self.total_runs.saturating_add(1);
        self.total_kills = self.total_kills.saturating_add(kills);
        self.total_absorbed = self.total_absorbed.saturating_add(absorbed);
        if total_score > self.high_score {
            self.high_score = total_score;
        }
        if max_chain > self.best_chain {
            self.best_chain = max_chain;
        }
        self.bgm_track %= BGM_TRACK_COUNT;
    }
}
