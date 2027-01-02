package dev.skyforge.ai.motion;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import dev.skyforge.ai.forge.Blueprint;
import dev.skyforge.ai.forge.Forge;
import dev.skyforge.client.Draw;
import dev.skyforge.suit.SuitHelper;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import net.minecraft.client.Minecraft;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.phys.Vec3;

/** What a racing suit leaves behind it: two strands of light wound round the path it really flew, shaking off sparks. */
final class Ribbon {
   private static final int LIFE = 30;
   private static final Map<Integer, Ribbon> ALL = new HashMap<>();

   /** One point of the path. {@code far} is how long the path was when it got there; {@code last} ends a strand. */
   private static final class Knot {
      Vec3 at;
      double far;
      int age;
      boolean last;
   }

   private final List<Knot> path = new ArrayList<>();
   private Vec3 was;
   private double far;
   private int hot, soft;
   private boolean grand, going;

   private Ribbon() {
   }

   private static Vec3 heart(Player p) {
      return p.position().add(0, 0.7, 0);
   }

   static void tick() {
      Minecraft mc = Minecraft.getInstance();
      if (mc.level == null) {
         ALL.clear();
         return;
      }
      if (mc.isPaused()) {
         return;
      }
      for (Player p : mc.level.players()) {
         Blueprint b = Forge.of(SuitHelper.active(p));
         Ribbon r = ALL.get(p.getId());
         if (r == null) {
            if (b == null || !b.trail) {
               continue;
            }
            ALL.put(p.getId(), r = new Ribbon());
         }
         r.step(p, b);
      }
      ALL.entrySet().removeIf(e -> mc.level.getEntity(e.getKey()) == null);
   }

   private void step(Player p, Blueprint b) {
      path.removeIf(k -> ++k.age >= LIFE);
      Vec3 now = heart(p), before = was;
      was = now;
      double pace = before == null ? 0 : before.distanceTo(now);
      if (b == null || !b.trail || p.onGround() || p.isInvisible() || pace < 0.6 || pace > 12) {
         if (going && !path.isEmpty()) {
            path.get(path.size() - 1).last = true;
         }
         going = false;
         return;
      }
      going = true;
      grand = b.flagship;
      hot = b.flame >= 0 ? b.flame : b.glow;
      soft = b.flame >= 0 ? Jets.mix(b.flame, 0xFFFFFF, 0.22F) : Jets.mix(b.glow, 0xFFFFFF, 0.15F);
      far += pace;
      Knot k = new Knot();
      k.at = now;
      k.far = far;
      path.add(k);
      var dice = p.getRandom();
      Vec3 step = now.subtract(before);
      for (int i = 0; i < (grand ? 3 : 2); i++) {            // shaken off the strands, a little behind the feet
         Vec3 out = new Vec3(dice.nextGaussian(), dice.nextGaussian(), dice.nextGaussian()).scale(0.07);
         Puffs.spark(now.subtract(step.scale(0.4 + dice.nextDouble())).subtract(step.normalize().scale(1.5)).add(out.scale(4)), out.add(step.scale(0.12)), i == 0 ? soft : hot);
      }
   }

   static void render(VertexConsumer vc, PoseStack pose, Vec3 cam, float partial, float time) {
      for (Map.Entry<Integer, Ribbon> e : ALL.entrySet()) {
         Ribbon r = e.getValue();
         if (r.path.isEmpty()) {
            continue;
         }
         Vec3 head = null;
         if (r.going && Minecraft.getInstance().level.getEntity(e.getKey()) instanceof Player p) {
            head = p.getPosition(partial).add(0, 0.7, 0);
         }
         r.draw(vc, pose, cam, partial, time, head);
      }
   }

   private static Vec3 curve(Vec3 a, Vec3 b, Vec3 c, Vec3 d, double t) {
      double t2 = t * t, t3 = t2 * t;
      return b.scale(2).add(c.subtract(a).scale(t)).add(a.scale(2).subtract(b.scale(5)).add(c.scale(4)).subtract(d).scale(t2))
         .add(b.scale(3).subtract(a).subtract(c.scale(3)).add(d).scale(t3)).scale(0.5);
   }

   private void draw(VertexConsumer vc, PoseStack pose, Vec3 cam, float partial, float time, Vec3 head) {
      int n = path.size();
      for (int i = 0; i + 1 < n; i++) {
         Knot b = path.get(i), c = path.get(i + 1);
         if (b.last) {
            continue;
         }
         boolean tip = i + 2 == n && head != null;
         Vec3 end = tip ? head : c.at;                       // drawn to where the suit is now, between two ticks
         Vec3 a = i > 0 && !path.get(i - 1).last ? path.get(i - 1).at : b.at, d = i + 2 < n && !c.last ? i + 3 == n && head != null ? head : path.get(i + 2).at : end;
         double run = b.at.distanceTo(end), away = b.at.distanceTo(cam);
         int cuts = Mth.clamp((int)Math.ceil(run / (away > 60 ? 2.5 : 0.6)), 1, 12);
         Vec3[] last = new Vec3[2];
         for (int q = 0; q <= cuts; q++) {
            double t = q / (double)cuts, at = Mth.lerp(t, b.far, c.far);
            float age = Mth.clamp((float)Mth.lerp(t, b.age, c.age) + partial, 0, LIFE) / LIFE;
            Vec3 mid = curve(a, b.at, end, d, t), way = curve(a, b.at, end, d, Math.min(1, t + 0.05)).subtract(curve(a, b.at, end, d, Math.max(0, t - 0.05)));
            way = way.lengthSqr() < 1.0E-8 ? new Vec3(1, 0, 0) : way.normalize();
            Vec3 side = way.cross(Math.abs(way.y) > 0.95 ? new Vec3(1, 0, 0) : new Vec3(0, 1, 0)).normalize(), up = way.cross(side);
            // gathered at the feet, widest half way, and it opens up as it cools
            double wide = (grand ? 0.42 : 0.3) * Math.min(1, age * 9) + age * 0.55, turn = at * 0.75 - time * 0.12;
            float pulse = (float)Math.pow(Math.max(0, Math.sin(at * 0.3 - time * 0.55)), 6);
            float near = Mth.clamp(((float)mid.distanceTo(cam) - 1.5F) / 2.5F, 0, 1), fade = (1 - age) * (1 - age) * near;
            Vec3[] now = new Vec3[2];
            for (int s = 0; s < 2; s++) {
               double w = turn + s * Math.PI;
               now[s] = mid.add(side.scale(Math.cos(w) * wide)).add(up.scale(Math.sin(w) * wide)).subtract(cam);
               if (last[s] != null && fade > 0.01F) {
                  float thick = (0.05F + 0.05F * pulse) * (1 - 0.6F * age);
                  int rgb = s == 0 ? hot : soft;
                  Draw.beam(vc, pose, last[s], now[s], thick * 2.2F, hot, fade * (0.1F + 0.16F * pulse));
                  Draw.beam(vc, pose, last[s], now[s], thick, rgb, fade * 0.38F);
                  Draw.beam(vc, pose, last[s], now[s], thick * 0.3F, Jets.mix(rgb, 0xFFFFFF, 0.25F + 0.5F * pulse), fade * (0.35F + 0.4F * pulse));
               }
            }
            if (grand && q < cuts && q % 2 == 0 && age < 0.6F && Mth.frac((float)(at * 3.7 + Math.floor(time / 3) * 0.37)) < 0.3F) {
               Draw.beam(vc, pose, now[0], now[1], 0.012F, soft, fade * 0.45F);       // the strands arc across to each other
            }
            last = now;
         }
      }
   }
}
