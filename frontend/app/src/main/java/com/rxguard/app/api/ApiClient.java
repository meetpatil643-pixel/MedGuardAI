package com.rxguard.app.api;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.SocketTimeoutException;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.UUID;

/** Blocking client for the MediGuard FastAPI backend. No Android imports, so it can be tested on a PC. */
public class ApiClient {
    /** One image to upload. */
    public static final class Upload {
        final String name, mime;
        final byte[] data;

        public Upload(String name, String mime, byte[] data) {
            this.name = name;
            this.mime = mime;
            this.data = data;
        }
    }

    private static final String JSON = "application/json; charset=utf-8";
    private final String base;
    private final String token;
    private static final int READ_MS = 60_000;

    public ApiClient(String baseUrl, String token) {
        this.base = baseUrl.endsWith("/") ? baseUrl : baseUrl + "/";
        this.token = token;
    }

    public JSONObject health() throws ApiException {
        return call("GET", "health", null, null, null);
    }

    /** Returns {patient_id, token}. signupKey is only needed if the server sets MEDIGUARD_SIGNUP_KEY. */
    public JSONObject register(String signupKey) throws ApiException {
        return call("POST", "api/v1/patients", new byte[0], JSON, signupKey);
    }

    /** One image returns a Prescription; 2 to 4 images return a Batch. */
    public JSONObject analyze(List<Upload> images) throws ApiException {
        String boundary = "rx" + UUID.randomUUID().toString().replace("-", "");
        String field = images.size() == 1 ? "file" : "files";
        ByteArrayOutputStream body = new ByteArrayOutputStream();
        try {
            for (Upload image : images) {
                body.write(("--" + boundary + "\r\nContent-Disposition: form-data; name=\"" + field
                        + "\"; filename=\"" + image.name + "\"\r\nContent-Type: " + image.mime + "\r\n\r\n")
                        .getBytes(StandardCharsets.UTF_8));
                body.write(image.data);
                body.write("\r\n".getBytes(StandardCharsets.UTF_8));
            }
            body.write(("--" + boundary + "--\r\n").getBytes(StandardCharsets.UTF_8));
        } catch (IOException impossible) {
            throw new IllegalStateException(impossible);
        }
        // OCR runs one image after another on the server, so allow time per image
        int readMs = Math.min(120_000 * images.size(), 480_000);
        return call("POST", "api/v1/prescriptions/analyze", body.toByteArray(),
                "multipart/form-data; boundary=" + boundary, null, readMs);
    }

    public JSONObject prescription(String id) throws ApiException {
        return call("GET", "api/v1/prescriptions/" + id, null, null, null);
    }

    public JSONObject confirm(JSONObject request) throws ApiException {
        return call("POST", "api/v1/medicines/confirm", bytes(request), JSON, null);
    }

    public JSONObject safetyCheck(JSONObject request) throws ApiException {
        return call("POST", "api/v1/safety/check", bytes(request), JSON, null);
    }

    public JSONObject schedule(JSONObject request) throws ApiException {
        return call("POST", "api/v1/schedule/generate", bytes(request), JSON, null);
    }

    /** Removes the prescription, its stored image and the medicines confirmed from it. */
    public void deletePrescription(String id) throws ApiException {
        call("DELETE", "api/v1/prescriptions/" + id, null, null, null);
    }

    /** Removes one confirmed medicine. */
    public void deleteMedicine(String id) throws ApiException {
        call("DELETE", "api/v1/medicines/" + id, null, null, null);
    }

    public void deleteAccount() throws ApiException {
        call("DELETE", "api/v1/patients/me", null, null, null);
    }

    /** Authenticated binary download, used for the OCR line crops. path is as returned by the server. */
    public byte[] download(String path) throws ApiException {
        HttpURLConnection connection = null;
        try {
            connection = open("GET", path.startsWith("/") ? path.substring(1) : path, READ_MS);
            if (connection.getResponseCode() != 200)
                throw new ApiException(connection.getResponseCode(), "download_failed", "Image could not be loaded");
            return readAll(connection.getInputStream());
        } catch (IOException e) {
            throw cannotConnect(e);
        } finally {
            if (connection != null) connection.disconnect();
        }
    }

    private static byte[] bytes(JSONObject json) {
        return json.toString().getBytes(StandardCharsets.UTF_8);
    }

    private HttpURLConnection open(String method, String path, int readMs) throws IOException, ApiException {
        URL url;
        try {
            url = new URL(base + path);
        } catch (java.net.MalformedURLException e) {
            throw new ApiException(0, "bad_url", "The server address is not valid: " + base);
        }
        if (!(url.openConnection() instanceof HttpURLConnection))
            throw new ApiException(0, "bad_url", "The server address must start with http:// or https://");
        HttpURLConnection connection = (HttpURLConnection) url.openConnection();
        connection.setRequestMethod(method);
        connection.setConnectTimeout(8_000);
        connection.setReadTimeout(readMs);
        if (token != null) connection.setRequestProperty("Authorization", "Bearer " + token);
        return connection;
    }

    private JSONObject call(String method, String path, byte[] body, String type, String signupKey)
            throws ApiException {
        return call(method, path, body, type, signupKey, READ_MS);
    }

    private JSONObject call(String method, String path, byte[] body, String type, String signupKey, int readMs)
            throws ApiException {
        HttpURLConnection connection = null;
        boolean connected = false;
        try {
            connection = open(method, path, readMs);
            if (signupKey != null && !signupKey.isEmpty()) connection.setRequestProperty("X-Signup-Key", signupKey);
            if (body != null) {
                connection.setDoOutput(true);
                connection.setRequestProperty("Content-Type", type);
                connection.setFixedLengthStreamingMode(body.length);
            }
            connection.connect(); // after the request is set up. A failure here means the server was never reached
            connected = true;
            if (body != null) {
                try (OutputStream out = connection.getOutputStream()) {
                    out.write(body);
                }
            }
            int status = connection.getResponseCode();
            // In streaming mode the platform may discard a 401 body, so the status alone must be enough.
            if (status == 401) throw unauthorized();
            InputStream stream = status < 400 ? connection.getInputStream() : connection.getErrorStream();
            String text = stream == null ? "" : new String(readAll(stream), StandardCharsets.UTF_8);
            return unwrap(status, text);
        } catch (java.net.HttpRetryException e) {
            if (e.responseCode() == 401) throw unauthorized();
            throw connected ? interrupted(e, readMs) : cannotConnect(e);
        } catch (IOException e) {
            throw connected ? interrupted(e, readMs) : cannotConnect(e);
        } finally {
            if (connection != null) connection.disconnect();
        }
    }

    private static ApiException unauthorized() {
        return new ApiException(401, "unauthorized", "The server rejected this device's key or signup key.");
    }

    /** Every endpoint answers {success, data, error}. */
    private static JSONObject unwrap(int status, String text) throws ApiException {
        try {
            JSONObject envelope = new JSONObject(text);
            if (envelope.getBoolean("success")) return envelope.getJSONObject("data");
            JSONObject error = envelope.getJSONObject("error");
            StringBuilder message = new StringBuilder(error.getString("message"));
            JSONArray details = error.optJSONArray("details");
            for (int i = 0; details != null && i < details.length(); i++) {
                JSONObject detail = details.optJSONObject(i);
                if (detail != null && detail.has("message"))
                    message.append('\n').append(detail.optString("field")).append(": ").append(detail.optString("message"));
                else if (detail != null && detail.has("file"))
                    message.append('\n').append(detail.optString("file"));
            }
            throw new ApiException(status, error.getString("code"), message.toString());
        } catch (JSONException e) {
            throw new ApiException(status, "bad_response",
                    "Unexpected reply from the server (HTTP " + status + "). Check the server address.");
        }
    }

    /** The server could not be reached at all (wrong address, backend stopped, firewall, other network). */
    private ApiException cannotConnect(IOException e) {
        String kind = e instanceof SocketTimeoutException ? "timeout" : "network";
        return new ApiException(0, kind, "Cannot reach the server at " + base + "\n"
                + "• Is the backend running? Start it with: python -m uvicorn main:app --host 0.0.0.0 --port 8000\n"
                + "• Emulator: the address must be http://10.0.2.2:8000/. A real phone needs your PC's Wi-Fi IP "
                + "(for example http://192.168.1.20:8000/) in Patient Profile > Server address.\n"
                + "• The phone and the PC must be on the same Wi-Fi, and the PC firewall must allow port 8000.");
    }

    /** The connection worked but the reply did not arrive. */
    private ApiException interrupted(IOException e, int readMs) {
        if (e instanceof SocketTimeoutException)
            return new ApiException(0, "timeout", "The server was reached but did not finish within "
                    + readMs / 1000 + " seconds. Try a smaller or clearer photo, or one image at a time.");
        return new ApiException(0, "network", "The connection to the server was interrupted. Please try again.");
    }

    private static byte[] readAll(InputStream in) throws IOException {
        try (InputStream stream = in) {
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            byte[] buffer = new byte[8192];
            for (int n; (n = stream.read(buffer)) != -1; ) out.write(buffer, 0, n);
            return out.toByteArray();
        }
    }
}
