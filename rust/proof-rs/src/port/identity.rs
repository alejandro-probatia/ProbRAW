//! Match cryptography's Ed25519 SubjectPublicKeyInfo and PKCS#8 encodings.
use super::{UNHANDLED, fingerprint};
use ed25519::pkcs8::KeypairBytes;
use ed25519_dalek::SigningKey;
use pkcs8::{EncodePrivateKey, EncodePublicKey, LineEnding, PrivateKeyInfoRef, pkcs5::pbes2};

use zeroize::Zeroizing;

pub(super) struct Identity {
    pub private_pem: Zeroizing<String>,
    pub public_pem: String,
    pub public_sha256: String,
}

pub(super) fn generate(passphrase: Option<&str>) -> Result<Identity, String> {
    // The Python implementation emits PKCS#8 v1 with no optional public key.
    let mut pair = KeypairBytes {
        secret_key: [0; 32],
        public_key: None,
    };
    getrandom::fill(&mut pair.secret_key).map_err(|_| UNHANDLED)?;
    let public = SigningKey::from_bytes(&pair.secret_key).verifying_key();
    let der = pair.to_pkcs8_der().map_err(|_| UNHANDLED)?;
    let private_pem = if let Some(password) = passphrase.filter(|p| !p.is_empty()) {
        let mut salt = [0u8; 16];
        let mut iv = [0u8; 16];
        getrandom::fill(&mut salt).map_err(|_| UNHANDLED)?;
        getrandom::fill(&mut iv).map_err(|_| UNHANDLED)?;
        // Parameters observed on the reference cryptography wheel.
        let params = pbes2::Parameters::generate_pbkdf2_sha256_aes256cbc(2048, &salt, iv)
            .map_err(|_| UNHANDLED)?;
        let info = PrivateKeyInfoRef::try_from(der.as_bytes()).map_err(|_| UNHANDLED)?;
        let encrypted = info
            .encrypt_with_params(params, password.as_bytes())
            .map_err(|_| UNHANDLED)?;
        encrypted.to_pem("ENCRYPTED PRIVATE KEY", LineEnding::LF)
    } else {
        der.to_pem("PRIVATE KEY", LineEnding::LF)
    }
    .map_err(|_| UNHANDLED)?;
    let public_pem = public
        .to_public_key_pem(LineEnding::LF)
        .map_err(|_| UNHANDLED)?;
    Ok(Identity {
        private_pem,
        public_pem,
        public_sha256: fingerprint(&public)?,
    })
}
