// CloudFront Function (viewer request). S3 has no folders, so point a page address at its file:
// /sales/bedok/ and /sales/bedok -> /sales/bedok/index.html
function handler(event) {
  var request = event.request;
  var uri = request.uri;
  if (uri.endsWith("/")) {
    request.uri = uri + "index.html";
  } else if (uri.lastIndexOf(".") < uri.lastIndexOf("/")) {
    request.uri = uri + "/index.html";
  }
  return request;
}
