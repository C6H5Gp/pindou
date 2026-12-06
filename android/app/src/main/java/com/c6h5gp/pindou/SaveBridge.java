package com.c6h5gp.pindou;

import android.content.ContentValues;
import android.content.Context;
import android.net.Uri;
import android.os.Build;
import android.os.Environment;
import android.provider.MediaStore;
import android.util.Base64;
import android.webkit.JavascriptInterface;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;

/** JS 侧 Pindou.save(name, mime, dataUrlOrText) / Pindou.read(name) 的实现。
    file:// 页面不能 fetch 本地资源，色卡与预设改由这里读。 */
public class SaveBridge {

    private final Context context;

    public SaveBridge(Context context) {
        this.context = context;
    }

    @JavascriptInterface
    public String read(String name) {
        try (InputStream is = context.getAssets().open(name)) {
            ByteArrayOutputStream bos = new ByteArrayOutputStream();
            byte[] buf = new byte[8192];
            int n;
            while ((n = is.read(buf)) > 0) bos.write(buf, 0, n);
            return bos.toString("UTF-8");
        } catch (Exception e) {
            return null;
        }
    }

    @JavascriptInterface
    public String save(String name, String mime, String payload) {
        try {
            byte[] bytes;
            if (payload != null && payload.startsWith("data:")) {
                int comma = payload.indexOf(',');
                if (comma < 0) return "ERR:数据格式不对";
                bytes = Base64.decode(payload.substring(comma + 1), Base64.DEFAULT);
            } else {
                bytes = payload == null ? new byte[0] : payload.getBytes(StandardCharsets.UTF_8);
            }

            String safe = name == null ? "pindou.txt" : name.replaceAll("[\\\\/:*?\"<>|]", "_");
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                ContentValues cv = new ContentValues();
                cv.put(MediaStore.Downloads.DISPLAY_NAME, safe);
                cv.put(MediaStore.Downloads.MIME_TYPE, mime == null ? "application/octet-stream" : mime);
                cv.put(MediaStore.Downloads.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS + "/Pindou");
                cv.put(MediaStore.Downloads.IS_PENDING, 1);

                Uri uri = context.getContentResolver()
                        .insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, cv);
                if (uri == null) return "ERR:无法在 Download 创建文件";

                OutputStream os = context.getContentResolver().openOutputStream(uri);
                if (os == null) return "ERR:无法写入文件";
                os.write(bytes);
                os.flush();
                os.close();

                cv.clear();
                cv.put(MediaStore.Downloads.IS_PENDING, 0);
                context.getContentResolver().update(uri, cv, null, null);
                return "OK:Download/Pindou/" + safe;
            }

            File dir = new File(context.getExternalFilesDir(Environment.DIRECTORY_DOWNLOADS), "Pindou");
            if (!dir.exists() && !dir.mkdirs()) return "ERR:无法创建目录";
            File f = new File(dir, safe);
            FileOutputStream fo = new FileOutputStream(f);
            fo.write(bytes);
            fo.flush();
            fo.close();
            return "OK:" + f.getAbsolutePath();
        } catch (Exception e) {
            return "ERR:" + e;
        }
    }
}
