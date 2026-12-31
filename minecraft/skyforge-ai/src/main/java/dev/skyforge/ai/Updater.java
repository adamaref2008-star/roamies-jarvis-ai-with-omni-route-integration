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
   private static final Pattern JAR = Pattern.compile("skyforge-(\\d+(?:\\.\\d+)*)\\.jar");
   private static volatile List<String> say = List.of();

   private Updater() {
   }

   static void start() {
      if (Look.UPDATES.get()) {
         Thread t = new Thread(Updater::run, "Skyforge updates");
         t.setDaemon(true);
         t.start();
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

   private static void run() {
      try {
         Path own = ModList.get().getModFileById("skyforge").getFile().getFilePath(), mods = FMLPaths.MODSDIR.get().toRealPath();
         if (!Files.isRegularFile(own) || !own.toRealPath().getParent().equals(mods)) {
            return;                                     // not a jar in the mods folder: nothing of ours to replace
         }
         Path kept = Files.createDirectories(FMLPaths.GAMEDIR.get().resolve("skyforge-update"));
         tidy(own, mods, kept);
         news(kept);
         JsonObject latest = JsonParser.parseString(new String(get("latest.json", 1 << 20), StandardCharsets.UTF_8)).getAsJsonObject();
         String version = latest.get("version").getAsString(), file = latest.get("file").getAsString();
         if (!version.matches("\\d+(\\.\\d+)*") || compare(version, SuitLink.VERSION) <= 0 || !file.matches("[\\w.-]+\\.zip")) {
            return;
         }
         Path target = mods.resolve("skyforge-" + version + ".jar");
         if (!Files.exists(target)) {
            LOG.info("[Skyforge] {} is out, fetching it", version);
            byte[] patch = get(file, MOST);
            if (!hash(patch).equals(latest.get("sha256").getAsString())) {
               throw new IOException("the download arrived damaged");
            }
            Path zip = kept.resolve("download.zip"), made = kept.resolve("new.jar");
            Files.write(zip, patch);
            Path base = kept.resolve("base-" + latest.get("base").getAsString() + ".jar");
            if (!Files.exists(base) && SuitLink.VERSION.equals(latest.get("base").getAsString())) {
               Files.copy(own, base);                   // later versions are built on this one too
            }
            build(zip, List.of(own, base), made);
            Files.writeString(kept.resolve("news.json"), latest.toString());
            Files.move(made, target, StandardCopyOption.REPLACE_EXISTING);
            Files.deleteIfExists(zip);
         }
         LOG.info("[Skyforge] {} is ready for the next start", version);
         say = List.of("§b[Skyforge] §f" + version + " is ready. Restart Minecraft to play it.");
         Minecraft mc = Minecraft.getInstance();
         mc.execute(() -> SystemToast.add(mc.getToasts(), SystemToast.SystemToastId.PERIODIC_NOTIFICATION, Component.literal("Skyforge " + version + " is ready"), Component.literal("Restart Minecraft to play it")));
      } catch (InterruptedException e) {
         Thread.currentThread().interrupt();
      } catch (Exception e) {
         LOG.warn("[Skyforge] no update this time: {}", e.toString());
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
            byte[] data = zip.getEntry("f/" + name) != null ? read(zip, "f/" + name) : o.has("t") ? lines(find(old, name, o.get("b").getAsString()), o.getAsJsonArray("t")) : find(old, name, want);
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

   private static byte[] find(List<ZipFile> old, String name, String want) throws IOException {
      for (ZipFile z : old) {
         if (z.getEntry(name) != null) {
            byte[] data = read(z, name);
            if (hash(data).equals(want)) {
               return data;
            }
         }
      }
      throw new IOException(name + " is missing here; this copy needs one full download");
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
