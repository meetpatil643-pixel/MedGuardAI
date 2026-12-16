package com.rxguard.app;

import android.content.Context;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

/**
 * Uploads made from this phone (server prescription ids, time, number of lines read).
 * The backend has no "list prescriptions" endpoint, so the app remembers the ids itself and
 * reloads each one with GET /api/v1/prescriptions/{id}. No medical details are stored here.
 */
final class History {
    static final class Entry {
        final List<String> ids;
        final long time;
        final int count;

        Entry(List<String> ids, long time, int count) {
            this.ids = ids;
            this.time = time;
            this.count = count;
        }
    }

    private static final String KEY = "history";
    private static final int MAX = 20;

    static List<Entry> list(Context context) {
        List<Entry> out = new ArrayList<>();
        String raw = Store.get(context, KEY);
        if (raw.isEmpty()) return out;
        for (String line : raw.split(";")) {
            String[] parts = line.split("\\|");
            if (parts.length != 3) continue;
            try {
                out.add(new Entry(new ArrayList<>(Arrays.asList(parts[0].split("\\+"))),
                        Long.parseLong(parts[1]), Integer.parseInt(parts[2])));
            } catch (NumberFormatException ignored) {
                // skip a damaged entry
            }
        }
        return out;
    }

    static void add(Context context, List<String> ids, int count) {
        if (ids.isEmpty()) return;
        List<Entry> all = list(context);
        all.add(0, new Entry(new ArrayList<>(ids), System.currentTimeMillis(), count));
        save(context, all.size() > MAX ? all.subList(0, MAX) : all);
    }

    /** Drops every entry that contains one of these ids. */
    static void remove(Context context, List<String> ids) {
        List<Entry> keep = new ArrayList<>();
        for (Entry entry : list(context)) {
            boolean hit = false;
            for (String id : entry.ids) if (ids.contains(id)) hit = true;
            if (!hit) keep.add(entry);
        }
        save(context, keep);
    }

    static void clear(Context context) {
        Store.put(context, KEY, "");
    }

    private static void save(Context context, List<Entry> entries) {
        List<String> lines = new ArrayList<>();
        for (Entry e : entries) lines.add(String.join("+", e.ids) + "|" + e.time + "|" + e.count);
        Store.put(context, KEY, String.join(";", lines));
    }
}
