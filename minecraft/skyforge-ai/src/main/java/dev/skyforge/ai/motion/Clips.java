package dev.skyforge.ai.motion;

import dev.kosmx.playerAnim.api.TransformType;
import dev.kosmx.playerAnim.api.layered.IAnimation;
import dev.kosmx.playerAnim.api.layered.KeyframeAnimationPlayer;
import dev.kosmx.playerAnim.core.data.KeyframeAnimation;
import dev.kosmx.playerAnim.core.util.Vec3f;
import dev.kosmx.playerAnim.minecraftApi.PlayerAnimationFactory;
import dev.kosmx.playerAnim.minecraftApi.PlayerAnimationRegistry;
import java.util.HashMap;
import java.util.Map;
import net.minecraft.client.player.AbstractClientPlayer;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.packs.PackType;
import net.minecraft.server.packs.repository.Pack;
import net.minecraft.server.packs.repository.PackSource;
import net.minecraft.util.Mth;
import net.neoforged.bus.api.IEventBus;
import net.neoforged.neoforge.event.AddPackFindersEvent;

/**
 * The flight moves out of the "Skyforge Flight Animations" resource pack, and the layer that hands the mixed result to Player Animator.
 * Another pack with the same file replaces them.
 */
public final class Clips {
   private static final String[] LIMBS = {"rightArm", "leftArm", "rightLeg", "leftLeg"};
   private static final Vec3f NONE = new Vec3f(0, 0, 0);

   private record Clip(KeyframeAnimation from, float[][] ticks) {
   }

   private static final Map<String, Clip> READ = new HashMap<>();

   private Clips() {
   }

   static void start(IEventBus bus) {
      bus.addListener((AddPackFindersEvent e) -> {
         if (e.getPackType() == PackType.CLIENT_RESOURCES) {
            e.addPackFinders(ResourceLocation.fromNamespaceAndPath("skyforge", "resourcepacks/flight_animations"), PackType.CLIENT_RESOURCES,
               Component.literal("Skyforge Flight Animations"), PackSource.BUILT_IN, true, Pack.Position.BOTTOM);
         }
      });
      PlayerAnimationFactory.ANIMATION_DATA_FACTORY.registerFactory(ResourceLocation.fromNamespaceAndPath("skyforge", "flight"), 900, Layer::new);
   }

   /** The way this style does a move, or everybody's way if it has none of its own. */
   static float[] at(dev.skyforge.ai.gear.FlightStyle.Fly style, String name, float time) {
      String own = style.clips + name;
      return at(!style.clips.isEmpty() && PlayerAnimationRegistry.getAnimation(ResourceLocation.fromNamespaceAndPath("skyforge", "flight_" + own)) != null ? own : name, time);
   }

   /** A move at a time in ticks, laid out like {@link Flight}'s own numbers. Loops go round; the others hold their last pose. */
   static float[] at(String name, float time) {
      if (!(PlayerAnimationRegistry.getAnimation(ResourceLocation.fromNamespaceAndPath("skyforge", "flight_" + name)) instanceof KeyframeAnimation now)) {
         return new float[Flight.SIZE];
      }
      Clip clip = READ.get(name);
      if (clip == null || clip.from != now) {
         READ.put(name, clip = read(now));
      }
      float[][] all = clip.ticks;
      int n = all.length;
      time = now.isInfinite() ? Mth.positiveModulo(time, n) : Mth.clamp(time, 0, n - 1);
      int a = Math.min(n - 1, (int)time), b = now.isInfinite() ? (a + 1) % n : Math.min(n - 1, a + 1);
      float[] out = new float[Flight.SIZE];
      for (int i = 0; i < out.length; i++) {
         out[i] = Mth.lerp(time - a, all[a][i], all[b][i]);
      }
      return out;
   }

   /** For looking at: a move that is over starts again after a moment. */
   static float[] again(String name, int time) {
      at(name, 0);
      Clip clip = READ.get(name);
      return at(name, clip == null || clip.from.isInfinite() ? time : time % (clip.ticks.length + 12));
   }

   /** Lets Player Animator play it once through and writes down every tick. */
   private static Clip read(KeyframeAnimation from) {
      KeyframeAnimationPlayer play = new KeyframeAnimationPlayer(from);
      float[][] ticks = new float[Math.max(1, from.endTick + 1)][Flight.SIZE];
      for (float[] t : ticks) {
         play.setupAnim(0);
         for (int k = 0; k < 4; k++) {
            Vec3f v = play.get3DTransform(LIMBS[k], TransformType.ROTATION, 0, NONE);
            t[k * 3] = v.getX();
            t[k * 3 + 1] = v.getY();
            t[k * 3 + 2] = v.getZ();
         }
         t[Flight.HEAD] = play.get3DTransform("head", TransformType.ROTATION, 0, NONE).getX();
         Vec3f body = play.get3DTransform("body", TransformType.ROTATION, 0, NONE);
         t[Flight.TILT] = -body.getX() * Mth.RAD_TO_DEG;
         t[Flight.LEAN] = body.getZ() * Mth.RAD_TO_DEG;
         t[Flight.SINK] = play.get3DTransform("body", TransformType.POSITION, 0, NONE).getY();
         play.tick();
      }
      return new Clip(from, ticks);
   }

   /** What Player Animator asks, once per part and frame. The tilt of the whole body stays with the suit, which hangs its flames on it. */
   private record Layer(AbstractClientPlayer who) implements IAnimation {
      @Override
      public boolean isActive() {
         return Motion.of(who).flight.weight(1) > 0.01F;
      }

      @Override
      public Vec3f get3DTransform(String part, TransformType kind, float partial, Vec3f was) {
         if (kind != TransformType.ROTATION) {
            return was;
         }
         Flight f = Motion.of(who).flight;
         float w = f.weight(partial);
         if (part.equals("head")) {
            return new Vec3f(was.getX() + f.at(Flight.HEAD, partial) * w, was.getY(), was.getZ());
         }
         for (int k = 0; k < 4; k++) {
            if (LIMBS[k].equals(part)) {
               if (k < 2) {
                  w *= 1 - f.free(k, partial);
               }
               return new Vec3f(Mth.lerp(w, was.getX(), f.at(k * 3, partial)), Mth.lerp(w, was.getY(), f.at(k * 3 + 1, partial)), Mth.lerp(w, was.getZ(), f.at(k * 3 + 2, partial)));
            }
         }
         return was;
      }

      @Override
      public void setupAnim(float partial) {
      }
   }
}
