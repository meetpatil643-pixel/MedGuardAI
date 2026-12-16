package com.rxguard.app.api;

/** A failed call. status 0 means the server was never reached or sent something unreadable. */
public class ApiException extends Exception {
    public final int status;
    public final String code;

    public ApiException(int status, String code, String message) {
        super(message);
        this.status = status;
        this.code = code;
    }
}
