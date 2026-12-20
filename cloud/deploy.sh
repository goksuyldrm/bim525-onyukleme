#!/usr/bin/env bash
# AWS CloudShell'de çalıştırılır (Stockholm, eu-north-1). Kimlik bilgisi gerekmez;
# CloudShell oturum açan kullanıcının yetkisini kullanır.
#   unzip bim525_paket.zip && cd bim525-onyukleme && bash cloud/deploy.sh
set -euo pipefail
REGION=eu-north-1
ACC=$(aws sts get-caller-identity --query Account --output text)
BUCKET="bim525-onyukleme-${ACC}"
FN=bim525-onyukleme-karar
ROLE=bim525-onyukleme-lambda-rol
BASE="https://${BUCKET}.s3.${REGION}.amazonaws.com"
cd "$(dirname "$0")/.."

echo "1/6 S3 kovası: ${BUCKET}"
aws s3api create-bucket --bucket "$BUCKET" --region "$REGION" \
  --create-bucket-configuration LocationConstraint="$REGION" >/dev/null 2>&1 || echo "   (kova zaten var)"
aws s3api put-public-access-block --bucket "$BUCKET" --public-access-block-configuration \
  BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=false,RestrictPublicBuckets=false

echo "2/6 Okuma izni (yalnızca audio/ ve web/) ve CORS"
cat > /tmp/policy.json <<EOF
{"Version":"2012-10-17","Statement":[{"Sid":"OkumaIzni","Effect":"Allow","Principal":"*",
 "Action":"s3:GetObject","Resource":["arn:aws:s3:::${BUCKET}/audio/*","arn:aws:s3:::${BUCKET}/web/*"]}]}
EOF
if ! aws s3api put-bucket-policy --bucket "$BUCKET" --policy file:///tmp/policy.json 2>/tmp/err; then
  echo "   Hesap düzeyindeki 'Block Public Access' politikayı engelledi:"; cat /tmp/err
  echo "   S3 > Block Public Access settings for this account > 'Block public bucket policies' kapatılıp betik yeniden çalıştırılmalı."
  exit 1
fi
cat > /tmp/cors.json <<'EOF'
{"CORSRules":[{"AllowedOrigins":["*"],"AllowedMethods":["GET","HEAD"],"AllowedHeaders":["*"],
 "ExposeHeaders":["Content-Range","Content-Length","Accept-Ranges","ETag"],"MaxAgeSeconds":3000}]}
EOF
aws s3api put-bucket-cors --bucket "$BUCKET" --cors-configuration file:///tmp/cors.json

echo "3/6 Ses dosyaları ve oynatıcı yükleniyor"
aws s3 cp audio/out/ "s3://${BUCKET}/audio/" --recursive --exclude "*" --include "*.mp3" \
  --content-type audio/mpeg --only-show-errors
aws s3 cp audio/out/manifest.json "s3://${BUCKET}/audio/manifest.json" --only-show-errors
aws s3 cp client/ "s3://${BUCKET}/web/" --recursive --only-show-errors

echo "4/6 Lambda rolü"
cat > /tmp/trust.json <<'EOF'
{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Service":"lambda.amazonaws.com"},"Action":"sts:AssumeRole"}]}
EOF
if ! aws iam get-role --role-name "$ROLE" >/dev/null 2>&1; then
  aws iam create-role --role-name "$ROLE" --assume-role-policy-document file:///tmp/trust.json >/dev/null
  aws iam attach-role-policy --role-name "$ROLE" \
    --policy-arn arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole
  sleep 12   # rolün yayılması için
fi
ROLE_ARN=$(aws iam get-role --role-name "$ROLE" --query Role.Arn --output text)

echo "5/6 Lambda fonksiyonu: ${FN}"
(cd cloud/lambda && zip -q -j /tmp/fn.zip index.mjs)
if aws lambda get-function --function-name "$FN" --region "$REGION" >/dev/null 2>&1; then
  aws lambda update-function-code --function-name "$FN" --zip-file fileb:///tmp/fn.zip --region "$REGION" >/dev/null
else
  aws lambda create-function --function-name "$FN" --runtime nodejs22.x --handler index.handler \
    --role "$ROLE_ARN" --zip-file fileb:///tmp/fn.zip --memory-size 128 --timeout 5 \
    --architectures arm64 --region "$REGION" \
    --environment "Variables={BUCKET_URL=${BASE}/audio,LAMBDA_MS_PER_MB=200}" >/dev/null
fi
aws lambda wait function-active-v2 --function-name "$FN" --region "$REGION"

echo "6/6 Function URL (herkese açık, CORS açık)"
aws lambda create-function-url-config --function-name "$FN" --auth-type NONE --region "$REGION" \
  --cors 'AllowOrigins=*,AllowMethods=GET,AllowHeaders=*' >/dev/null 2>&1 || true
aws lambda add-permission --function-name "$FN" --region "$REGION" --statement-id urlInvoke \
  --action lambda:InvokeFunctionUrl --principal '*' --function-url-auth-type NONE >/dev/null 2>&1 || true
aws lambda add-permission --function-name "$FN" --region "$REGION" --statement-id urlInvoke2 \
  --action lambda:InvokeFunction --principal '*' --invoked-via-function-url >/dev/null 2>&1 || true
URL=$(aws lambda get-function-url-config --function-name "$FN" --region "$REGION" --query FunctionUrl --output text)

echo
echo "Sınama:"
curl -s "${URL}?method=M1&next_id=s02"; echo
curl -s -o /dev/null -w "S3 Range isteği: HTTP %{http_code} (206 olmalı)\n" -H "Range: bytes=0-99" "${BASE}/audio/s01.mp3"
echo
echo "=== Bu üç satırı Claude'a gönderin ==="
echo "PAGE=${BASE}/web/player.html"
echo "LAMBDA_URL=${URL}"
echo "BUCKET_URL=${BASE}/audio"
