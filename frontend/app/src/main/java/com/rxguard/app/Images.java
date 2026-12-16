package com.rxguard.app;

import android.content.Context;
import android.graphics.*;
import android.media.ExifInterface;
import android.net.Uri;
import android.os.Build;
import android.widget.ImageView;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;

/** Loads downsized, upright bitmaps so large photos do not exhaust memory or exceed the server limit. */
final class Images {
    static void load(ImageView view, Uri uri) {
        try {
            view.setImageBitmap(bitmap(view.getContext(), uri, 1024));
        } catch (IOException | RuntimeException e) {
            view.setImageResource(R.drawable.ic_image);
        }
    }

    /** The server accepts only JPEG/PNG up to 8 MB, so every photo (including HEIC/WebP) is re-encoded. */
    static byte[] jpeg(Context context, Uri uri) throws IOException {
        Bitmap source = bitmap(context, uri, 2000);
        Bitmap flat = Bitmap.createBitmap(source.getWidth(), source.getHeight(), Bitmap.Config.ARGB_8888);
        Canvas canvas = new Canvas(flat);
        canvas.drawColor(Color.WHITE); // transparent PNG areas would otherwise turn black
        canvas.drawBitmap(source, 0, 0, null);
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        flat.compress(Bitmap.CompressFormat.JPEG, 85, out);
        return out.toByteArray();
    }

    private static Bitmap bitmap(Context context, Uri uri, int max) throws IOException {
        if (Build.VERSION.SDK_INT >= 28) {
            return ImageDecoder.decodeBitmap(ImageDecoder.createSource(context.getContentResolver(), uri),
                    (decoder, info, source) -> {
                        decoder.setAllocator(ImageDecoder.ALLOCATOR_SOFTWARE);
                        int longest = Math.max(info.getSize().getWidth(), info.getSize().getHeight());
                        if (longest > max)
                            decoder.setTargetSize(Math.max(1, info.getSize().getWidth() * max / longest),
                                    Math.max(1, info.getSize().getHeight() * max / longest));
                    });
        }
        BitmapFactory.Options options = new BitmapFactory.Options();
        options.inJustDecodeBounds = true;
        try (InputStream in = context.getContentResolver().openInputStream(uri)) {
            BitmapFactory.decodeStream(in, null, options);
        }
        options.inSampleSize = 1;
        while (Math.max(options.outWidth, options.outHeight) / options.inSampleSize > max) options.inSampleSize *= 2;
        options.inJustDecodeBounds = false;
        Bitmap decoded;
        try (InputStream in = context.getContentResolver().openInputStream(uri)) {
            decoded = BitmapFactory.decodeStream(in, null, options);
        }
        if (decoded == null) throw new IOException("Not a readable image");
        int degrees = 0;
        try (InputStream in = context.getContentResolver().openInputStream(uri)) {
            int o = new ExifInterface(in).getAttributeInt(ExifInterface.TAG_ORIENTATION, 1);
            degrees = o == ExifInterface.ORIENTATION_ROTATE_90 ? 90 : o == ExifInterface.ORIENTATION_ROTATE_180 ? 180
                    : o == ExifInterface.ORIENTATION_ROTATE_270 ? 270 : 0;
        }
        if (degrees == 0) return decoded;
        Matrix matrix = new Matrix();
        matrix.postRotate(degrees);
        return Bitmap.createBitmap(decoded, 0, 0, decoded.getWidth(), decoded.getHeight(), matrix, true);
    }
}
