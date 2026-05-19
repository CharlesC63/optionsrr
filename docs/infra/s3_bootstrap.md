The S3 bucket `s3://optionsrr-models/` in AWS account 569016464204, region
`us-east-1`, is assumed to be provisioned out-of-band before any model artifacts
are uploaded. Terraform that codifies the bucket, IAM roles, and bucket policy
will be delivered in a follow-up `infra/` PR; this PR only establishes the
registry write path. The artifact path convention is
`s3://optionsrr-models/<sleeve_or_node>/v<X.Y.Z>/{model.joblib,schema.json,config.yaml}`.

The AWS profile `optionsrr` must be configured locally via
`aws configure --profile optionsrr` using credentials provided by Charles before
any real S3 artifact URIs are validated at promotion time. Until then,
`scripts/promote.py` accepts `file://` URIs as a local-artifact fallback so that
Stage 1 (Lead-C regime model build) can proceed without a live S3 bucket.
`promote.py` records the URI as-is and does not upload artifacts; uploading is
the Quant's responsibility.
