package dev.skyforge.ai;

import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import com.mojang.logging.LogUtils;
import dev.skyforge.ai.view.Look;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.security.MessageDigest;
import java.time.Duration;
import java.util.ArrayList;
import java.util.HexFormat;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.stream.Stream;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;
import java.util.zip.ZipOutputStream;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.components.toasts.SystemToast;
import net.minecraft.network.chat.Component;
import net.neoforged.fml.ModList;
import net.neoforged.fml.loading.FMLPaths;
import org.slf4j.Logger;

/**
 * Keeps the mod up to date by itself. When the game starts it looks for a newer version, downloads only the files that changed and puts the
 * new jar together from those and the one already here. The new jar is used from the next start on. Nothing is told to anyone.
 */
public final class Updater {
   private static final Logger LOG = LogUtils.getLogger();
   private static final String HOME = System.getProperty("skyforge.updates",
      "https://raw.githubusercontent.com/adamaref2008-star/roamies-jarvis-ai-with-omni-route-integration/main/minecraft/skyforge-ai/update/");
   private static final int MOST = 64 << 20;
   private static final Pattern JAR = Pattern.compile("skyforge-(\\d+(?:\\.\\d+)*)(?: ?\\(\\d+\\)| - .{1,12})?\\.jar");
   /** Minutes between two looks while the game stays open. */
   private static final int AGAIN = 20;
   private static volatile List<String> say = List.of();
   /** What the last look came to, for the settings screen. */
   private static volatile String state = "Not checked yet";
   private static volatile boolean busy;
   private static String told = "";

   private Updater() {
   }

   static void start() {
      Thread t = new Thread(() -> {
         try {
            while (true) {
               if (Look.UPDATES.get()) {
                  run(false);
               } else {
                  state = "Turned off";
               }
               Thread.sleep(Duration.ofMinutes(AGAIN));
            }
         } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
         }
      }, "Skyforge updates");
      t.setDaemon(true);
      t.start();
   }

   public static String state() {
      return state;
   }

   public static String version() {
      return SuitLink.VERSION;
   }

   /** The button. */
   public static void now() {
      if (!busy) {
         state = "Checking...";
         Thread t = new Thread(() -> run(true), "Skyforge update check");
         t.setDaemon(true);
         t.start();
      }
   }

   /** The same thing is only said once, however often it is looked at. */
   private static void tell(String s) {
      if (!told.equals(s)) {
         told = s;
         List<String> all = new ArrayList<>(say);
         all.add("\u00a7b[Skyforge] \u00a7f" + s);
         say = all;
      }
   }

   /** Said once, the first time you are in a world. */
   static void joined() {
      Minecraft mc = Minecraft.getInstance();
      List<String> now = say;
      if (mc.player != null && !now.isEmpty()) {
         say = List.of();
         now.forEach(s -> mc.player.displayClientMessage(Component.literal(s), false));
      }
   }

   private static synchronized void run(boolean asked) {
      busy = true;
      try {
         Path own = ModList.get().getModFileById("skyforge").getFile().getFilePath(), mods = FMLPaths.MODSDIR.get().toRealPath();
         if (!Files.isRegularFile(own) || !own.toRealPath().getParent().equals(mods)) {
            LOG.info("[Skyforge] running from {}, not from a jar in {}: updates are off", own, mods);
            state = "Can't update: not in the mods folder";
            return;
         }
         Path kept = Files.createDirectories(FMLPaths.GAMEDIR.get().resolve("skyforge-update"));
         tidy(own, mods, kept);
         news(kept);
         JsonObject latest = JsonParser.parseString(new String(get("latest.json", 1 << 20), StandardCharsets.UTF_8)).getAsJsonObject();
         String version = latest.get("version").getAsString(), file = latest.get("file").getAsString();
         if (!version.matches("\\d+(\\.\\d+)*") || compare(version, SuitLink.VERSION) <= 0 || !file.matches("[\\w.-]+\\.zip")) {
            LOG.info("[Skyforge] {} is the newest version", SuitLink.VERSION);
            state = "You have the newest version";
            return;
         }
         Path target = mods.resolve("skyforge-" + version + ".jar");
         if (!Files.exists(target)) {
            LOG.info("[Skyforge] {} is out, fetching it", version);
            state = "Downloading " + version + "...";
            byte[] patch = get(file, MOST);
            if (!hash(patch).equals(latest.get("sha256").getAsString())) {
               throw new IOException("the download arrived damaged");
            }
            Path zip = kept.resolve("download.zip"), made = kept.resolve("new.jar");
            Files.write(zip, patch);
            List<Path> have = new ArrayList<>(List.of(own));           // ours is enough; copies kept by older versions can only help
            try (Stream<Path> all = Files.list(kept)) {
               all.filter(p -> p.getFileName().toString().matches("(base-[\\d.]+|previous)\\.jar")).forEach(have::add);
            }
            build(zip, have, made);
            Files.writeString(kept.resolve("news.json"), latest.toString());
            Files.move(made, target, StandardCopyOption.REPLACE_EXISTING);
            Files.deleteIfExists(zip);
         }
         LOG.info("[Skyforge] {} is ready for the next start", version);
         state = version + " is ready: restart Minecraft";
         if (told.contains(version + " is ready")) {
            return;
         }
         tell(version + " is ready. Close Minecraft and start it again to play it.");
         Minecraft mc = Minecraft.getInstance();
         mc.execute(() -> SystemToast.add(mc.getToasts(), SystemToast.SystemToastId.PERIODIC_NOTIFICATION, Component.literal("Skyforge " + version + " is ready"), Component.literal("Restart Minecraft to play it")));
      } catch (InterruptedException e) {
         Thread.currentThread().interrupt();
      } catch (java.net.ConnectException | java.net.http.HttpTimeoutException | java.nio.channels.UnresolvedAddressException | java.net.UnknownHostException e) {
         LOG.warn("[Skyforge] no update this time, GitHub can't be reached: {}", e.toString());
         state = "Can't reach GitHub, trying again later";
      } catch (Exception e) {
         LOG.warn("[Skyforge] no update this time: {}", e.toString());
         state = "Didn't work: " + (e.getMessage() == null ? e.getClass().getSimpleName() : e.getMessage());
         tell("The update didn't work: " + (e.getMessage() == null ? e.toString() : e.getMessage()) + ". It tries again in " + AGAIN + " minutes.");
      } finally {
         busy = false;
      }
   }

   /** Older copies of the mod leave the mods folder; the last one is kept in case it is wanted back. */
   private static void tidy(Path own, Path mods, Path kept) throws IOException {
      try (Stream<Path> all = Files.list(mods)) {
         for (Path p : all.toList()) {
            Matcher m = JAR.matcher(p.getFileName().toString());
            if (m.matches() && !Files.isSameFile(p, own) && compare(m.group(1), SuitLink.VERSION) < 0) {
               try {
                  Files.move(p, kept.resolve("previous.jar"), StandardCopyOption.REPLACE_EXISTING);
               } catch (IOException e) {
                  LOG.info("[Skyforge] {} is still in use and stays until next time", p.getFileName());
               }
            }
         }
      }
   }

   private static void news(Path kept) throws IOException {
      Path at = kept.resolve("news.json");
      if (!Files.exists(at)) {
         return;
      }
      JsonObject o = JsonParser.parseString(Files.readString(at)).getAsJsonObject();
      if (o.get("version").getAsString().equals(SuitLink.VERSION)) {
         List<String> out = new ArrayList<>(List.of("§b[Skyforge] §fUpdated to " + SuitLink.VERSION));
         for (JsonElement e : o.getAsJsonArray("news")) {
            out.add("§7 - " + e.getAsString());
         }
         out.addAll(say);
         say = out;
         Files.delete(at);
      }
   }

   /** Every file of the new jar is checked against its fingerprint, wherever it came from. */
   private static void build(Path patch, List<Path> have, Path out) throws IOException {
      List<ZipFile> old = new ArrayList<>();
      try (ZipFile zip = new ZipFile(patch.toFile()); ZipOutputStream to = new ZipOutputStream(Files.newOutputStream(out))) {
         for (Path p : have) {
            if (Files.exists(p)) {
               old.add(new ZipFile(p.toFile()));
            }
         }
         JsonArray all = JsonParser.parseString(new String(read(zip, "plan.json"), StandardCharsets.UTF_8)).getAsJsonArray();
         for (JsonElement e : all) {
            JsonObject o = e.getAsJsonObject();
            String name = o.get("n").getAsString(), want = o.get("h").getAsString();
            byte[] data = zip.getEntry("f/" + name) != null ? read(zip, "f/" + name) : made(old, name, want, o);
            if (!hash(data).equals(want)) {
               throw new IOException(name + " doesn't match");
            }
            to.putNextEntry(new ZipEntry(name));
            to.write(data);
            to.closeEntry();
         }
      } finally {
         for (ZipFile z : old) {
            z.close();
         }
      }
   }

   /** As it is in a jar we have, or made from whichever older one of it we have. */
   private static byte[] made(List<ZipFile> old, String name, String want, JsonObject o) throws IOException {
      byte[] same = find(old, name, want);
      if (same == null && o.has("a")) {
         for (JsonElement e : o.getAsJsonArray("a")) {
            byte[] from = find(old, name, e.getAsJsonObject().get("b").getAsString());
            if (from != null) {
               return lines(from, e.getAsJsonObject().getAsJsonArray("t"));
            }
         }
      }
      if (same == null) {
         throw new IOException(name + " is missing here, this copy needs one full download");
      }
      return same;
   }

   private static byte[] find(List<ZipFile> old, String name, String want) throws IOException {
      for (ZipFile z : old) {
         if (z.getEntry(name) != null) {
            byte[] data = read(z, name);
            if (hash(data).equals(want)) {
               return data;
            }
         }
      }
      return null;
   }

   /** A changed text: runs of lines from the old one, and new lines between them. */
   private static byte[] lines(byte[] old, JsonArray how) {
      String[] had = new String(old, StandardCharsets.UTF_8).split("(?<=\n)");
      StringBuilder out = new StringBuilder();
      for (JsonElement e : how) {
         if (e.isJsonArray()) {
            for (int i = e.getAsJsonArray().get(0).getAsInt(); i < e.getAsJsonArray().get(1).getAsInt(); i++) {
               out.append(had[i]);
            }
         } else {
            out.append(e.getAsString());
         }
      }
      return out.toString().getBytes(StandardCharsets.UTF_8);
   }

   private static byte[] read(ZipFile z, String name) throws IOException {
      ZipEntry e = z.getEntry(name);
      if (e == null) {
         throw new IOException(name + " is not in the download");
      }
      try (var in = z.getInputStream(e)) {
         return in.readAllBytes();
      }
   }

   private static byte[] get(String file, int most) throws IOException, InterruptedException {
      try (HttpClient web = HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(15)).followRedirects(HttpClient.Redirect.NORMAL).build()) {
         var answer = web.send(HttpRequest.newBuilder(URI.create(HOME + file)).timeout(Duration.ofMinutes(3)).build(), HttpResponse.BodyHandlers.ofInputStream());
         try (var in = answer.body()) {
            if (answer.statusCode() != 200) {
               throw new IOException("answer " + answer.statusCode());
            }
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            byte[] some = new byte[65536];
            for (int n; (n = in.read(some)) > 0; ) {
               out.write(some, 0, n);
               if (out.size() > most) {
                  throw new IOException("too big");
               }
            }
            return out.toByteArray();
         }
      }
   }

   private static String hash(byte[] data) {
      try {
         return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(data));
      } catch (java.security.NoSuchAlgorithmException e) {
         throw new IllegalStateException(e);
      }
   }

   private static int compare(String a, String b) {
      String[] x = a.split("\\."), y = b.split("\\.");
      for (int i = 0; i < Math.max(x.length, y.length); i++) {
         int d = Integer.compare(i < x.length ? Integer.parseInt(x[i]) : 0, i < y.length ? Integer.parseInt(y[i]) : 0);
         if (d != 0) {
            return d;
         }
      }
      return 0;
   }
}
