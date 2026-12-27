import io
from datetime import UTC, datetime, timedelta
from pathlib import Path

from botocore.exceptions import ClientError


class FakeS3:
    """An in-memory bucket with the few calls the Lambdas use."""

    def __init__(self, objects=None):
        self.objects = dict(objects or {})
        self.writes = []
        self.copies = []
        self.stored = {key: self._time(i) for i, key in enumerate(self.objects)}  # in the order given

    @staticmethod
    def _time(n):
        return datetime(2026, 1, 1, tzinfo=UTC) + timedelta(hours=n)

    def get_object(self, Bucket, Key):  # noqa: N803
        if Key not in self.objects:
            raise ClientError({"Error": {"Code": "NoSuchKey"}}, "GetObject")
        return {"Body": io.BytesIO(self.objects[Key])}

    def put_object(self, Bucket, Key, Body, IfNoneMatch=None, ContentType=None, CacheControl=None):  # noqa: N803
        if IfNoneMatch and Key in self.objects:
            raise ClientError({"Error": {"Code": "PreconditionFailed"}}, "PutObject")
        self.objects[Key] = Body
        self.writes.append(Key)

    def copy_object(self, Bucket, Key, CopySource):  # noqa: N803
        if CopySource["Key"] not in self.objects:
            raise ClientError({"Error": {"Code": "NoSuchKey"}}, "CopyObject")
        self.objects[Key] = self.objects[CopySource["Key"]]
        self.copies.append(f"{Bucket}/{Key}")
        self.writes.append(Key)

    def head_object(self, Bucket, Key):  # noqa: N803
        return {"LastModified": self.stored[Key]}

    def add(self, key, body):
        """Store an object later than everything before it."""
        self.objects[key] = body
        self.stored[key] = self._time(len(self.stored) + 1000)

    def download_file(self, Bucket, Key, path):  # noqa: N803
        Path(path).write_bytes(self.objects[Key])

    def upload_file(self, path, Bucket, Key, ExtraArgs=None):  # noqa: N803
        self.put_object(Bucket, Key, Path(path).read_bytes())
