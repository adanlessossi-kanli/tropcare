#!/bin/bash
# scripts/localstack-init.sh

# Créer le bucket S3
awslocal s3 mb s3://tropcare-documents

# Configurer le chiffrement SSE-S3 (AES-256) par défaut sur le bucket (Exigence 11.1)
awslocal s3api put-bucket-encryption \
  --bucket tropcare-documents \
  --server-side-encryption-configuration '{
    "Rules": [
      {
        "ApplyServerSideEncryptionByDefault": {
          "SSEAlgorithm": "AES256"
        },
        "BucketKeyEnabled": true
      }
    ]
  }'

# Créer le domaine OpenSearch
awslocal opensearch create-domain \
  --domain-name tropcare-knowledge \
  --engine-version OpenSearch_2.11

echo "LocalStack initialized: S3 bucket (SSE-AES256) and OpenSearch domain created"
