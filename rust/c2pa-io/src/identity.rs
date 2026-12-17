//! Local signing identities use the same names, algorithm and certificate
//! extensions as the Python application. Trust is never installed globally.
use openssl::{
    asn1::Asn1Time,
    bn::{BigNum, MsbOption},
    error::ErrorStack,
    hash::MessageDigest,
    pkey::{PKey, Private},
    rsa::Rsa,
    x509::{
        X509, X509Name, X509NameBuilder,
        extension::{
            AuthorityKeyIdentifier, BasicConstraints, ExtendedKeyUsage, KeyUsage,
            SubjectKeyIdentifier,
        },
    },
};
use std::{
    fs,
    io::Write,
    path::{Path, PathBuf},
};
use tempfile::NamedTempFile;
use zeroize::Zeroizing;

fn name(org: &str, common: &str) -> Result<X509Name, ErrorStack> {
    let mut subject = X509NameBuilder::new()?;
    subject.append_entry_by_text("O", org)?;
    subject.append_entry_by_text("CN", common)?;
    Ok(subject.build())
}

fn issue(
    subject: &X509Name,
    public: &PKey<Private>,
    ca: Option<&X509>,
    issuer: &PKey<Private>,
    now: i64,
) -> Result<X509, ErrorStack> {
    let mut cert = X509::builder()?;
    cert.set_version(2)?;
    let mut serial = BigNum::new()?;
    serial.rand(159, MsbOption::ONE, false)?;
    let serial = serial.to_asn1_integer()?;
    let before = Asn1Time::from_unix(now - 86400)?;
    let after = Asn1Time::from_unix(now + 86400 * if ca.is_none() { 3650 } else { 365 })?;
    cert.set_serial_number(&serial)?;
    cert.set_subject_name(subject)?;
    cert.set_issuer_name(ca.map(|c| c.subject_name()).unwrap_or(subject))?;
    cert.set_pubkey(public)?;
    cert.set_not_before(&before)?;
    cert.set_not_after(&after)?;
    let mut constraints = BasicConstraints::new();
    let mut usage = KeyUsage::new();
    constraints.critical();
    usage.critical().digital_signature();
    if ca.is_none() {
        constraints.ca();
        usage.key_cert_sign().crl_sign();
    }
    cert.append_extension(constraints.build()?)?;
    cert.append_extension(usage.build()?)?;
    if ca.is_some() {
        cert.append_extension(ExtendedKeyUsage::new().email_protection().build()?)?;
    }
    let ext =
        SubjectKeyIdentifier::new().build(&cert.x509v3_context(ca.map(|v| v.as_ref()), None))?;
    cert.append_extension(ext)?;
    if let Some(parent) = ca {
        let ext = AuthorityKeyIdentifier::new()
            .keyid(true)
            .build(&cert.x509v3_context(Some(parent), None))?;
        cert.append_extension(ext)?;
    }
    cert.sign(issuer, MessageDigest::sha256())?;
    Ok(cert.build())
}

fn generate(signer: &str) -> Result<(PKey<Private>, X509, X509), ErrorStack> {
    let root_key = PKey::from_rsa(Rsa::generate(2048)?)?;
    let key = PKey::from_rsa(Rsa::generate(2048)?)?;
    let now = chrono::Utc::now().timestamp();
    let root = name("ProbRAW local trust", "ProbRAW local C2PA root")?;
    let signer = if signer.is_empty() {
        "ProbRAW local signer"
    } else {
        signer
    };
    let subject = name(
        "ProbRAW local signer",
        &signer.chars().take(64).collect::<String>(),
    )?;
    let root = issue(&root, &root_key, None, &root_key, now)?;
    let leaf = issue(&subject, &key, Some(&root), &root_key, now)?;
    Ok((key, leaf, root))
}

pub(crate) fn ensure(base: &Path, signer: &str) -> Result<(PathBuf, PathBuf), String> {
    // Protect creation of the certificate/key pair on the first parallel export.
    static IDENTITY: std::sync::Mutex<()> = std::sync::Mutex::new(());
    let _guard = IDENTITY
        .lock()
        .map_err(|_| "Error al preparar la identidad C2PA")?;
    let secret = base.join("probraw-c2pa-private-key.pem");
    let chain = base.join("probraw-c2pa-cert-chain.pem");
    let root = base.join("probraw-c2pa-local-root.pem");
    let paths = [&secret, &chain, &root];
    if paths.iter().all(|p| p.is_file()) {
        return Ok((chain, secret));
    }
    // Never replace part of an existing identity. A single private file
    // belongs to its owner even if the corresponding public chain is absent.
    if paths.iter().any(|p| p.exists() || p.is_symlink()) {
        return Err(
            "Identidad C2PA local incompleta. Revisa el certificado, la raíz y la clave privada."
                .into(),
        );
    }
    fs::create_dir_all(base).map_err(|e| e.to_string())?;
    let (key, leaf, anchor) = generate(signer).map_err(|e| e.to_string())?;
    let private = Zeroizing::new(key.private_key_to_pem_pkcs8().map_err(|e| e.to_string())?);
    let anchor = anchor.to_pem().map_err(|e| e.to_string())?;
    let mut certificates = leaf.to_pem().map_err(|e| e.to_string())?;
    certificates.extend_from_slice(&anchor);
    let mut pending = Vec::new();
    for data in [private.as_slice(), &certificates, &anchor] {
        let mut file = NamedTempFile::new_in(base).map_err(|e| e.to_string())?;
        file.write_all(data).map_err(|e| e.to_string())?;
        file.as_file().sync_all().map_err(|e| e.to_string())?;
        pending.push(file);
    }
    for (file, path) in pending.into_iter().zip(paths) {
        file.persist_noclobber(path)
            .map_err(|e| e.error.to_string())?;
    }
    Ok((chain, secret))
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn simultaneous_first_use_has_a_single_complete_identity() {
        let dir = tempfile::tempdir().unwrap();
        let barrier = std::sync::Barrier::new(4);
        std::thread::scope(|s| {
            let jobs: Vec<_> = (0..4)
                .map(|_| {
                    s.spawn(|| {
                        barrier.wait();
                        ensure(dir.path(), "ProbRAW").unwrap()
                    })
                })
                .collect();
            let paths: Vec<_> = jobs.into_iter().map(|job| job.join().unwrap()).collect();
            assert!(paths.iter().all(|pair| pair == &paths[0]));
            let (cert, key) = &paths[0];
            let chain = X509::stack_from_pem(&fs::read(cert).unwrap()).unwrap();
            let pem = Zeroizing::new(fs::read(key).unwrap());
            assert!(
                chain[0]
                    .public_key()
                    .unwrap()
                    .public_eq(&PKey::private_key_from_pem(&pem).unwrap())
            );
        });
    }
    #[test]
    fn identity_is_reused_and_chained() {
        let folder = tempfile::tempdir().unwrap();
        let (cert, key) = ensure(folder.path(), "Sesión").unwrap();
        let chain = X509::stack_from_pem(&fs::read(&cert).unwrap()).unwrap();
        let pem = Zeroizing::new(fs::read(&key).unwrap());
        assert_eq!(chain.len(), 2);
        let public = chain[1].public_key().unwrap();
        assert!(chain[1].verify(&public).unwrap());
        assert!(chain[0].verify(&public).unwrap());
        assert!(
            chain[0]
                .public_key()
                .unwrap()
                .public_eq(&PKey::private_key_from_pem(&pem).unwrap())
        );
        assert_eq!(public.bits(), 2048);
        ensure(folder.path(), "Otra sesión").unwrap();
        assert!(fs::read(&key).unwrap() == *pem);
        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            assert_eq!(fs::metadata(&key).unwrap().permissions().mode() & 0o077, 0);
        }
        fs::remove_file(cert).unwrap();
        assert!(ensure(folder.path(), "A").is_err());
        assert!(fs::read(&key).unwrap() == *pem);
    }
}
