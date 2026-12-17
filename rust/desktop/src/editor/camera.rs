//! A camera assignment, a linked development and a standard output space
//! have different persistence and RAW decoding rules in the reference GUI.
use super::*;

#[derive(Clone, Copy)]
pub(super) enum Change {
    Assign,
    Linked,
    Standard { pending_input: bool },
}

impl Transition {
    pub(super) fn pending_input(self) -> bool {
        matches!(
            self,
            Self::Camera(Change::Standard {
                pending_input: true
            })
        )
    }
}

impl Editor {
    pub fn preview_input(&self) -> String {
        let path = if self.transition.pending_input() {
            self.history
                .last()
                .map(|edit| edit.space.as_str())
                .unwrap_or_default()
        } else {
            &self.photo.space
        };
        if Path::new(path).is_absolute() {
            path.into()
        } else {
            String::new()
        }
    }

    pub(super) fn prepare_profile(
        &self,
        photo: &mut Photo,
        recipe: &mut Value,
    ) -> Result<Transition> {
        let Some(session) = self.session.as_ref().filter(|_| photo.autosave) else {
            return Ok(Transition::Balance);
        };
        let file = Path::new(&photo.space);
        let linked = if file.is_absolute() {
            if photo.data["adjustment_profiles"]["icc"]["id"]
                .as_str()
                .is_none_or(str::is_empty)
            {
                return Ok(Transition::Balance);
            }
            let Some(settings) = session.linked_development(file)? else {
                return Ok(Transition::Camera(Change::Assign));
            };
            if settings["recipe"].is_object() {
                *recipe = settings["recipe"].clone();
                select_space(recipe, &photo.space);
            }
            photo.data["development_profile"] = settings["development_profile"].clone();
            Some(settings)
        } else {
            photo.data["development_profile"] = session.active_development()?.map_or_else(
                ||json!({"id":"","name":"Ajustes actuales","kind":"manual","profile_type":"basic"}),
                |(profile,_)|profile["development_profile"].clone());
            None
        };
        let current = session.recipe();
        for key in ["chart_reference", "argyll_colprof_args"] {
            recipe[key] = current[key].clone();
        }
        preview_controls(recipe);
        let (mut render, detail) =
            crate::photo::queue::current_controls(linked.as_ref().unwrap_or(&photo.data), recipe);
        if let Some(geometry) = photo.data["render_adjustments"].get("geometry") {
            render["geometry"] = geometry.clone();
        }
        photo.data["render_adjustments"] = render;
        photo.data["detail_adjustments"] = detail;
        let change = if linked.is_some() {
            Change::Linked
        } else {
            Change::Standard {
                pending_input: Path::new(&self.photo.space).is_absolute(),
            }
        };
        Ok(Transition::Camera(change))
    }
}
