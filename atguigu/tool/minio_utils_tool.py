import json

from minio import Minio

from atguigu.config.config import MinioConfig
from atguigu.tool.logger import logger

minio_client = None


def get_minio_client():
    global minio_client
    if not minio_client:
        try:
            minio_client = Minio(
                endpoint=MinioConfig.minio_endpoint,
                access_key=MinioConfig.minio_access_key,
                secret_key=MinioConfig.minio_secret_key,
                secure=False,
            )
            if not minio_client.bucket_exists(MinioConfig.minio_bucket_name):
                minio_client.make_bucket(MinioConfig.minio_bucket_name)

            # Example anonymous read-only bucket policy.
            policy = {
                "Version": "2012-10-17",
                "Statement": [
                    {
                        "Effect": "Allow",
                        "Principal": {"AWS": "*"},
                        "Action": ["s3:GetBucketLocation", "s3:ListBucket"],
                        "Resource": f"arn:aws:s3:::{MinioConfig.minio_bucket_name}",
                    },
                    {
                        "Effect": "Allow",
                        "Principal": {"AWS": "*"},
                        "Action": "s3:GetObject",
                        "Resource": f"arn:aws:s3:::{MinioConfig.minio_bucket_name}/*",
                    },
                ],
            }
            minio_client.set_bucket_policy(
                bucket_name=MinioConfig.minio_bucket_name, policy=json.dumps(policy)
            )
        except Exception as e:
            logger.error(f"minio客户端初始化失败{e}")
            raise e
    return minio_client
