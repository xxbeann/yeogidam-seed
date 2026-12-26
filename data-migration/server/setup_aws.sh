#!/bin/bash
# AWS 쪽 준비: 정한 문서 네 개를 등록하고, 그것만 쓸 수 있는 사용자를 만든다. 관리 권한이 있는 사람이 AWS 콘솔의 CloudShell(서울 리전)에서 돌린다:
#   bash data-migration/server/setup_aws.sh <운영 앱 서버 인스턴스 ID>
# 다시 돌려도 된다. 키는 만들지 않는다(README.md 「까는 순서」).
set -euo pipefail
export AWS_REGION=ap-northeast-2 AWS_DEFAULT_REGION=ap-northeast-2 AWS_PAGER=
INSTANCE=${1:?인스턴스 ID 를 적어 주세요}
[[ $INSTANCE =~ ^i-[0-9a-f]{8,17}$ ]] || { echo "인스턴스 ID 모양이 아닙니다." >&2; exit 1; }
HERE=$(cd "$(dirname "$0")" && pwd) NAME=yeogidam-batch
ACCOUNT=$(aws sts get-caller-identity --query Account --output text)
aws ec2 describe-instances --instance-ids "$INSTANCE" --query 'length(Reservations)' --output text > /dev/null || { echo "서울 리전에서 그 서버를 찾지 못했습니다." >&2; exit 1; }
for f in "$HERE"/ssm/*.json; do
    doc=$(basename "$f" .json)
    if aws ssm describe-document --name "$doc" > /dev/null 2>&1; then
        if out=$(aws ssm update-document --name "$doc" --content "file://$f" --document-version '$LATEST' --query DocumentDescription.DocumentVersion --output text 2>&1); then
            aws ssm update-document-default-version --name "$doc" --document-version "$out" > /dev/null; echo "$doc: 새 판 $out"
        elif [[ $out == *DuplicateDocumentContent* ]]; then echo "$doc: 그대로"
        else echo "$out" >&2; exit 1; fi
    else
        aws ssm create-document --name "$doc" --document-type Command --document-format JSON --content "file://$f" > /dev/null; echo "$doc: 등록함"
    fi
done
POLICY=$(mktemp); trap 'rm -f "$POLICY"' EXIT
sed -e "s/<계정 번호>/$ACCOUNT/g" -e "s/<운영 앱 서버 인스턴스 ID>/$INSTANCE/g" "$HERE/iam-policy.json" > "$POLICY"
ARN=arn:aws:iam::$ACCOUNT:policy/$NAME
if aws iam get-policy --policy-arn "$ARN" > /dev/null 2>&1; then
    echo "권한 $NAME 이 이미 있습니다. 내용을 바꿨으면 콘솔에서 고쳐 주세요."
else
    aws iam create-policy --policy-name "$NAME" --policy-document "file://$POLICY" > /dev/null; echo "권한 $NAME: 만듦"
fi
aws iam get-user --user-name "$NAME" > /dev/null 2>&1 || { aws iam create-user --user-name "$NAME" > /dev/null; echo "사용자 $NAME: 만듦"; }
aws iam attach-user-policy --user-name "$NAME" --policy-arn "$ARN"
echo "끝. 다음은 콘솔 IAM > 사용자 > $NAME 에서 액세스 키를 만드는 일입니다."
