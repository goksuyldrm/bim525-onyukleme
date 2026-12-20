#!/usr/bin/env bash
# Deney bitince tüm kaynakları siler (CloudShell'de çalıştırın).
set -uo pipefail
REGION=eu-north-1
ACC=$(aws sts get-caller-identity --query Account --output text)
BUCKET="bim525-onyukleme-${ACC}"
aws lambda delete-function --function-name bim525-onyukleme-karar --region "$REGION"
aws s3 rm "s3://${BUCKET}" --recursive && aws s3api delete-bucket --bucket "$BUCKET" --region "$REGION"
aws iam detach-role-policy --role-name bim525-onyukleme-lambda-rol \
  --policy-arn arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole
aws iam delete-role --role-name bim525-onyukleme-lambda-rol
echo "Silindi."
