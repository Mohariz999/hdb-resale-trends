import io

from botocore.exceptions import ClientError


class FakeS3:
    """An in-memory bucket with the few calls the Lambdas use."""

    def __init__(self, objects=None):
        self.objects = dict(objects or {})
        self.writes = []

    def get_object(self, Bucket, Key):  # noqa: N803
        if Key not in self.objects:
            raise ClientError({"Error": {"Code": "NoSuchKey"}}, "GetObject")
        return {"Body": io.BytesIO(self.objects[Key])}

    def put_object(self, Bucket, Key, Body, IfNoneMatch=None, ContentType=None):  # noqa: N803
        if IfNoneMatch and Key in self.objects:
            raise ClientError({"Error": {"Code": "PreconditionFailed"}}, "PutObject")
        self.objects[Key] = Body
        self.writes.append(Key)

    def copy_object(self, Bucket, Key, CopySource):  # noqa: N803
        if CopySource["Key"] not in self.objects:
            raise ClientError({"Error": {"Code": "NoSuchKey"}}, "CopyObject")
        self.objects[Key] = self.objects[CopySource["Key"]]
        self.writes.append(Key)
