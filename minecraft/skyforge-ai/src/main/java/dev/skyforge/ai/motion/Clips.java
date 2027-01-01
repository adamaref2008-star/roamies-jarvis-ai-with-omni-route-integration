package dev.skyforge.ai.motion;

import com.google.gson.Gson;
import com.mojang.logging.LogUtils;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.Map;
import net.minecraft.util.Mth;

/** The flight moves, as numbers inside the mod: a row per tick, laid out like {@link Flight}'s own joints. */
final class Clips {
   private static final class Clip {
      boolean loop;
      float[][] ticks;
   }

   private static final class Moves extends HashMap<String, Clip> {
   }

   private static final Map<String, Clip> ALL = load();

   private Clips() {
   }

   private static Map<String, Clip> load() {
      try (var in = new InputStreamReader(Clips.class.getResourceAsStream("/skyforge_flight/moves.json"), StandardCharsets.UTF_8)) {
         return new Gson().fromJson(in, Moves.class);
      } catch (Exception e) {
         LogUtils.getLogger().error("[Skyforge] the flight moves are missing", e);
         return Map.of();
      }
   }

   /** The way this style does a move, or everybody's way if it has none of its own. */
   static float[] at(dev.skyforge.ai.gear.FlightStyle.Fly style, String name, float time) {
      return at(ALL.containsKey(style.clips + name) ? style.clips + name : name, time);
   }

   /** A move at a time in ticks. Loops go round; the others hold their last pose. */
   static float[] at(String name, float time) {
      Clip clip = ALL.get(name);
      float[] out = new float[Flight.SIZE];
      if (clip == null) {
         return out;
      }
      int n = clip.ticks.length;
      time = clip.loop ? Mth.positiveModulo(time, n) : Mth.clamp(time, 0, n - 1);
      int a = Math.min(n - 1, (int)time), b = clip.loop ? (a + 1) % n : Math.min(n - 1, a + 1);
      for (int i = 0; i < out.length; i++) {
         out[i] = Mth.lerp(time - a, clip.ticks[a][i], clip.ticks[b][i]);
      }
      return out;
   }

   /** For looking at: a move that is over starts again after a moment. */
   static float[] again(String name, int time) {
      Clip clip = ALL.get(name);
      return at(name, clip == null || clip.loop ? time : time % (clip.ticks.length + 12));
   }
}
