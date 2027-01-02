package dev.skyforge.ai;

import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import com.mojang.logging.LogUtils;
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.TimeUnit;
import net.minecraft.client.Minecraft;
import org.slf4j.Logger;

/**
 * The line to the assistant. While its suit button is on, the app keeps a small file in the user's
 * home folder with a port and a one-time key; we look for it, connect to this same PC and nothing
 * else, and hang up when the file or the app goes away. The game never waits for any of this.
 */
public final class Link {
   private static final Logger LOG = LogUtils.getLogger();
   private static final BlockingQueue<String> OUT = new ArrayBlockingQueue<>(64);
   private static volatile boolean up;
   private static volatile String why = "Looking for the assistant...";
   private static final Object KNOCK = new Object();
   private static volatile boolean ours;
   public static volatile String name = "JARVIS";

   private Link() {
   }

   public static boolean up() {
      return up;
   }

   /** Why there is no link, in words for the player. */
   public static String why() {
      return why;
   }

   /** Look again now instead of at the next try. */
   public static void retry() {
      why = "Looking for the assistant...";
      synchronized (KNOCK) {
         KNOCK.notifyAll();
      }
   }

   /** The app's file. Java and the app can disagree about where "home" is, so every usual place is tried. */
   private static Path file() {
      String drive = System.getenv("HOMEDRIVE"), path = System.getenv("HOMEPATH");
      for (String home : new String[]{System.getProperty("user.home"), System.getenv("USERPROFILE"), System.getenv("HOME"),
         drive == null || path == null ? null : drive + path}) {
         try {
            if (home != null && Files.isRegularFile(Path.of(home, ".suitlink", "link.json"))) {
               return Path.of(home, ".suitlink", "link.json");
            }
         } catch (RuntimeException e) {
            LOG.debug("[Suit Link] skipped a home folder: {}", e.toString());
         }
      }
      return null;
   }

   /** This PC only. NeoForge asks Java for IPv6 first, and the app may be on either, so both are named outright. */
   private static Socket call(int port) throws IOException {
      IOException last = null;
      for (byte[] at : new byte[][]{{127, 0, 0, 1}, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1}}) {
         Socket s = new Socket(java.net.Proxy.NO_PROXY);
         try {
            s.connect(new InetSocketAddress(InetAddress.getByAddress(at), port), 1500);
            return s;
         } catch (IOException e) {
            s.close();
            last = last == null ? e : last;
         }
      }
      throw last;
   }

   static void start() {
      Thread t = new Thread(Link::run, "suitlink");
      t.setDaemon(true);
      t.start();
   }

   static void send(JsonObject message) {
      if (up) {
         OUT.offer(message.toString());          // full means the app is stuck: drop it, never wait
      }
   }

   static void send(String type, String text) {
      JsonObject o = new JsonObject();
      o.addProperty("t", type);
      o.addProperty("text", text);
      send(o);
   }

   public static void tell(String type, String text) {
      send(type, text);
   }

   /** A picture dropped on the forge screen, by its place on this PC, and what they want changed. */
   /** {@code where}: a file, a web address, or "clipboard" for what was copied. */
   public static void picture(String where, String words) {
      JsonObject o = new JsonObject();
      o.addProperty("t", "picture");
      o.addProperty("path", where);
      o.addProperty("text", words);
      send(o);
   }

   /** Called for every line the suit shows, ours included. */
   public static void suitSaid(String text) {
      if (up && !ours) {
         send("alert", text);
      }
   }

   /** Show the assistant's words in the helmet without hearing them back. Client thread only. */
   public static void show(String text) {
      quietly(() -> dev.skyforge.client.Wren.say(text));
   }

   /** Clear what is waiting, so the next line shows at once. Without it lines simply queue. */
   static void makeWay() {
      try {
         dev.skyforge.ai.mixin.WrenQueue.ai$lines().clear();
         dev.skyforge.ai.mixin.WrenQueue.ai$age(100000);
      } catch (Throwable e) {
         LOG.debug("[Suit Link] lines will queue: {}", e.toString());
      }
   }

   static void quietly(Runnable work) {
      ours = true;
      try {
         work.run();
      } finally {
         ours = false;
      }
   }

   private static String lastError = "";

   private static void run() {
      while (true) {
         try {
            Path file = file();
            if (file == null) {
               why = "Turn SUIT on in the assistant's window";
            } else {
               why = "App not answering. Turn SUIT off and on";
               talk(JsonParser.parseString(Files.readString(file)).getAsJsonObject());
            }
         } catch (Exception e) {
            if (!e.toString().equals(lastError)) {
               lastError = e.toString();
               LOG.warn("[Suit Link] not connected: {}", lastError);   // once, not every try
            }
         }
         if (up) {
            up = false;
            LOG.info("[Suit Link] disconnected");
            Minecraft.getInstance().execute(Commands::linkLost);
         }
         try {
            synchronized (KNOCK) {
               KNOCK.wait(1500);
            }
         } catch (InterruptedException e) {
            return;
         }
      }
   }

   private static void talk(JsonObject where) throws IOException {
      try (Socket s = call(where.get("port").getAsInt())) {
         s.setTcpNoDelay(true);
         s.setSoTimeout(12000);                   // the app says something at least every few seconds
         BufferedReader in = new BufferedReader(new InputStreamReader(s.getInputStream(), StandardCharsets.UTF_8));
         JsonObject hello = new JsonObject();
         hello.addProperty("t", "hello");
         hello.addProperty("key", where.get("key").getAsString());
         hello.addProperty("version", SuitLink.VERSION);
         hello.addProperty("forge", true);
         hello.addProperty("printer", true);
         write(s, hello.toString());
         JsonObject first = parse(in.readLine());
         if (first == null || !"welcome".equals(first.get("t").getAsString())) {
            return;
         }
         name = first.get("name").getAsString();
         OUT.clear();
         up = true;
         LOG.info("[Suit Link] connected to {}", name);
         Minecraft.getInstance().execute(Commands::linkMade);
         Thread writer = new Thread(() -> pump(s), "suitlink-out");
         writer.setDaemon(true);
         writer.start();
         String line;
         while ((line = in.readLine()) != null) {
            JsonObject o = parse(line);
            if (o != null) {
               if (o.has("name")) {
                  name = o.get("name").getAsString();
               }
               Minecraft.getInstance().execute(() -> Commands.receive(o));
            }
         }
      }
   }

   private static void pump(Socket s) {
      try {
         while (!s.isClosed()) {
            String line = OUT.poll(1, TimeUnit.SECONDS);
            if (line != null) {
               write(s, line);
            }
         }
      } catch (Exception e) {
         try {
            s.close();
         } catch (IOException ignored) {
         }
      }
   }

   private static void write(Socket s, String line) throws IOException {
      s.getOutputStream().write((line + "\n").getBytes(StandardCharsets.UTF_8));
      s.getOutputStream().flush();
   }

   private static JsonObject parse(String line) {
      try {
         return line == null ? null : JsonParser.parseString(line).getAsJsonObject();
      } catch (RuntimeException e) {
         return null;
      }
   }
}
