//! Python bindings for `src/probraw/profile/development.py`: generated from the signatures in `port.rs` by rust-anything.
//! Regenerate with `rust-anything refresh` after changing them.

#![allow(clippy::too_many_arguments)]
// Without the module (a front door links the crate as a plain library) nothing calls these.
#![cfg_attr(not(feature = "python-module"), allow(dead_code, unused_imports))]

#[cfg(not(feature = "python-module"))]
pub mod port;
#[cfg(feature = "python-module")]
include!("lib.rs");
