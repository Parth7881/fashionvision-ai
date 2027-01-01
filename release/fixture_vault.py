"""Ephemeral test CA. Never ship the fixture or its keys."""

from datetime import datetime, timedelta, timezone

import witness
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa


def certificates(client, server):
    def key():
        return rsa.generate_private_key(public_exponent=65537, key_size=2048)

    def name(dns):
        return x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, dns)])

    pem = serialization.Encoding.PEM
    ca = key()
    now = datetime.now(timezone.utc)  # noqa: UP017 - Python 3.10 controller

    def cert(dns, private, root=False):
        return (
            x509.CertificateBuilder()
            .issuer_name(name("fv-test-root"))
            .subject_name(name(dns))
            .public_key(private.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - timedelta(minutes=2))
            .not_valid_after(now + timedelta(minutes=25))
            .add_extension(
                x509.BasicConstraints(ca=root, path_length=None), critical=True
            )
            .add_extension(
                x509.SubjectAlternativeName([x509.DNSName(dns)]), critical=False
            )
            .sign(ca, hashes.SHA256())
            .public_bytes(pem)
        )

    anchor = cert("fv-test-root", ca, True)
    for path, prefix, dns in (
        (client, "client", "fv-cluster"),
        (server, "server", "fv-vault"),
    ):
        path.mkdir()
        private = key()
        witness.write(path / "ca.crt", anchor)
        witness.write(path / (prefix + ".crt"), cert(dns, private))
        witness.write(
            path / (prefix + ".key"),
            private.private_bytes(
                pem, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
            ),
        )
