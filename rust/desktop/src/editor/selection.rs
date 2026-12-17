//! Bind the panels to the highlighted file before the strip's decode timer.
//! The displayed raster still belongs to the previous file until decode succeeds.
use super::{Editor, Path, PathBuf, Photo, Result, Value, is_raw, preview_controls};

// A processed image has already passed through a transfer function.
// Inherit the selected display space, not its RAW development curve.
pub(super) fn raster_controls(photo: &Photo, recipe: &mut Value) {
    if !photo.data["recipe"].is_object() {
        // The pixels already include white balance. The neutral multipliers
        // are fixed, just as on File > Open. No camera gains were applied.
        recipe["white_balance_mode"] = Value::from("fixed");
        recipe["tone_curve"] = Value::from("linear");
    }
}

pub(super) struct Selection {
    pub(super) path: PathBuf,
    pub(super) photo: Photo,
    pub(super) recipe: Value,
}

impl Editor {
    pub fn selecting(&self) -> bool {
        self.choice.is_some()
    }

    pub(super) fn panel_source(&self) -> (&Path, &Photo, &Value) {
        match &self.choice {
            Some(s) => (&s.path, &s.photo, &s.recipe),
            None => (&self.path, &self.photo, &self.recipe),
        }
    }

    pub fn select_controls(&mut self, path: &str) -> Result<()> {
        if self.decoding() {
            return Err("Hay una imagen en proceso de lectura".into());
        }
        let path = Path::new(path);
        if self.choice.as_ref().is_some_and(|s| s.path == path) {
            return Ok(());
        }
        self.flush_photo()?;
        if path.as_os_str().is_empty() || (path == self.path && self.image.is_some()) {
            if self.choice.take().is_some()
                && let Some(s) = self.session.as_mut()
            {
                s.select_photo_profiles(&self.photo.data);
            }
            return Ok(());
        }
        let (root, name) = self
            .session
            .as_ref()
            .map(|s| s.location())
            .unwrap_or_default();
        let (photo, mut recipe) = Photo::open(path, root, name, "", None)?;
        if is_raw(path) {
            recipe = photo.visible(&recipe);
            preview_controls(&mut recipe);
        } else {
            raster_controls(&photo, &mut recipe);
        }
        if let Some(session) = self.session.as_mut() {
            session.select_photo_profiles(&photo.data);
        }
        self.choice = Some(Selection {
            path: path.to_owned(),
            photo,
            recipe,
        });
        Ok(())
    }

    pub(super) fn persist_selection(&mut self) -> Result<()> {
        if let Some(s) = &mut self.choice
            && s.photo.dirty
            && is_raw(&s.path)
        {
            s.photo.select_camera(self.session.as_ref());
            s.photo.save_adjustment(&s.path, &s.recipe)?;
        }
        Ok(())
    }
}
