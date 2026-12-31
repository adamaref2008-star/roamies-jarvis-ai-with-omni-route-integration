package dev.skyforge.ai.motion;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import dev.skyforge.client.Draw;
import java.util.HashMap;
import java.util.Map;
import net.minecraft.client.Minecraft;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.phys.Vec3;

/** The wrist blades: who has them out, and what they look like. */
public final class Edges {
   private static final int LIGHT = 0x5FE4FF;
   private static final Map<Integer, long[]> OUT = new HashMap<>();      // since when, until when

   private Edges() {
   }

   private static long now() {
      return Minecraft.getInstance().level == null ? 0 : Minecraft.getInstance().level.getGameTime();
   }

   public static void keep(int id, int ticks) {
      long now = now();
      long[] was = OUT.get(id);
      OUT.put(id, new long[]{was != null && was[1] >= now ? was[0] : now, now + ticks});
   }

   public static void clear() {
      OUT.clear();
   }

   /** How far the blades are out, 0 to 1. */
   static float out(Entity e, float partial) {
      long[] t = OUT.get(e.getId());
      if (t == null) {
         return 0;
      }
      float now = now() + partial;
      if (now > t[1]) {
         OUT.remove(e.getId());
         return 0;
      }
      return Mth.clamp(Math.min((now - t[0]) / 5, (t[1] - now) / 4), 0, 1);
   }

   /** One blade from a wrist: a soft skin, a hard core, and a short guard where it leaves the arm. */
   static void blade(VertexConsumer vc, PoseStack pose, Vec3 root, Vec3 way, float out, float time) {
      Vec3 tip = root.add(way.normalize().scale(0.95 * out));
      float hum = 0.9F + 0.1F * Mth.sin(time * 0.9F);
      Draw.beam(vc, pose, root, root.lerp(tip, 0.82), 0.05F, LIGHT, 0.35F * hum);
      Draw.beam(vc, pose, root, tip, 0.028F, LIGHT, 0.7F * hum);
      Draw.beam(vc, pose, root, tip, 0.011F, 0xFFFFFF, 0.9F);
   }

   /** The wearer's own two, coming in from the sides of the view and crossing on a swing. */
   static void own(VertexConsumer vc, PoseStack pose, float out, float swing, float time) {
      float cross = Mth.sin(Mth.clamp(swing, 0, 1) * Mth.PI);
      for (int side = -1; side <= 1; side += 2) {
         blade(vc, pose, new Vec3(side * (0.62 - 0.2 * cross), 0.5 - 0.12 * cross, -0.9), new Vec3(-side * (0.2 + 1.2 * cross), -0.42, -1), out, time);
      }
   }
}
