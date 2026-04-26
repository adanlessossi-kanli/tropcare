#!/bin/bash
# Generate RSA key pair for JWT RS256 signing

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Generate private key (2048-bit RSA)
openssl genrsa -out "$SCRIPT_DIR/jwt_private.pem" 2048

# Extract public key from private key
openssl rsa -in "$SCRIPT_DIR/jwt_private.pem" -pubout -out "$SCRIPT_DIR/jwt_public.pem"

echo "JWT RSA key pair generated:"
echo "  Private key: $SCRIPT_DIR/jwt_private.pem"
echo "  Public key:  $SCRIPT_DIR/jwt_public.pem"
