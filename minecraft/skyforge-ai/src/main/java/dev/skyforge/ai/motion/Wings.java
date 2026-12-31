package dev.skyforge.ai.motion;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import com.mojang.math.Axis;
import dev.skyforge.ai.forge.Forge;
import dev.skyforge.ai.gear.FlightStyle;
import dev.skyforge.ai.gear.FlightStyle.Wing;
import dev.skyforge.client.ClientState;
import dev.skyforge.client.Draw;
import dev.skyforge.client.gfx.Gfx;
import dev.skyforge.suit.SuitHelper;
import java.util.HashMap;
import java.util.Map;
import net.minecraft.client.Minecraft;
import net.minecraft.client.model.geom.ModelPart;
import net.minecraft.client.renderer.MultiBufferSource;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.phys.Vec3;

/**
 * Wings that unfold out of the back on take-off and are gone again on the ground. One skeleton for all four kinds: a shoulder and an elbow
 * on each side, spread, swept, beating and banking on their own. Only the kind decides what hangs from it.
 */
public final class Wings {
   private static final float INNER = 10.5F, OUTER = 13;
   private static final Map<Integer, Wings> ALL = new HashMap<>();
   /** The menu shows your own wings out while you stand there: null, or the move they are shown in. */
   public static String shown;

   private Wing kind = Wing.NONE;
   private float open, openOld, sweep = 0.4F, sweepOld = 0.4F, lift, liftOld, beat, beatOld, bank, bankOld, push, pushOld, yaw = Float.NaN;

   private Wings() {
   }

   static void clear() {
      ALL.clear();
   }

   /** 0 to 1: how far out this wearer's wings are. */
   static float out(Player p, float partial) {
      Wings w = ALL.get(p.getId());
      return w == null ? 0 : Mth.lerp(partial, w.openOld, w.open);
   }

   static void tick(Minecraft mc) {
      ALL.keySet().removeIf(id -> mc.level.getEntity(id) == null);
      for (Player p : mc.level.players()) {
         Wings w = ALL.get(p.getId());
         Wing want = own(p) ? Wing.NONE : FlightStyle.wing(p);
         if (w == null) {
            if (want == Wing.NONE) {
               continue;
            }
            ALL.put(p.getId(), w = new Wings());
         }
         w.move(p, want, p == mc.player ? shown : null);
         if (w.open == 0 && want == Wing.NONE) {
            ALL.remove(p.getId());
         }
      }
   }

   /** Some designed suits have grown wings of their own. */
   private static boolean own(Player p) {
      var suit = SuitHelper.active(p);
      var b = suit == null ? null : Forge.of(suit);
      return b != null && b.shape != null && b.shape.plates.stream().anyMatch(k -> k.on().startsWith("wing"));
   }

   private void move(Player p, Wing want, String show) {
      openOld = open;
      sweepOld = sweep;
      liftOld = lift;
      beatOld = beat;
      bankOld = bank;
      pushOld = push;
      var s = ClientState.POSES.get(p.getId());
      boolean fly = SuitHelper.active(p) != null && s != null && s.flying() || show != null, fast = show != null ? show.equals("cruise") : fly && s.boosting();
      boolean change = want != kind;
      if (change && open == 0) {
         kind = want;
         change = false;
      }
      open = Mth.clamp(open + (fly && !change && kind != Wing.NONE ? 0.05F : -0.085F), 0, 1);
      double dy = show != null ? 0 : p.getY() - p.yo, pace = show != null ? fast ? 1.5 : 0 : p.position().distanceTo(new Vec3(p.xo, p.yo, p.zo));
      float turn = Float.isNaN(yaw) ? 0 : Mth.wrapDegrees(p.getYRot() - yaw);
      yaw = p.getYRot();
      sweep += ((fast ? 1.02F : dy < -0.25 ? 0.75F : 0.42F - 0.12F * (float)Math.max(0, 1 - pace * 3)) - sweep) * 0.2F;
      lift += ((dy > 0.12 ? -0.16F : dy < -0.12 ? 0.42F : 0.12F) - lift) * 0.16F;
      bank += (Mth.clamp(turn / 9, -1, 1) - bank) * 0.25F;
      push += ((fast ? 1 : (float)Math.min(0.5, pace)) - push) * 0.2F;
      beat += dy > 0.12 ? 0.42F : fast ? 0.7F : 0.13F;
   }

   private static float due(float k, float order) {
      float t = Mth.clamp(k * 1.7F - order * 0.7F, 0, 1), b = t - 1;
      return t <= 0 ? 0 : 1 + 1.9F * b * b * b + 0.9F * b * b;
   }

   static void draw(PoseStack pose, MultiBufferSource buffers, int light, Player p, ModelPart body, float partial, float age) {
      Wings w = ALL.get(p.getId());
      float k = w == null ? 0 : Mth.lerp(partial, w.openOld, w.open);
      if (k <= 0) {
         return;
      }
      Mech.Paint paint = Mech.paint(p);
      float pulse = 0.8F + 0.2F * Mth.sin(age * 0.2F), push = Mth.lerp(partial, w.pushOld, w.push);
      for (int round = 0; round < 3; round++) {
         if (round == 2 && w.kind != Wing.LIGHT && w.kind != Wing.JET) {
            break;
         }
         Mech m = round < 2 ? new Mech(pose, buffers, light, round == 1) : null;
         VertexConsumer glow = round == 2 ? w.kind == Wing.JET ? Gfx.fire(buffers) : Gfx.energy(buffers) : null;
         for (int side = -1; side <= 1; side += 2) {
            pose.pushPose();
            body.translateAndRotate(pose);
            pose.translate(side * 2.3F / 16, 2.4F / 16, 3.3F / 16);
            if (m != null) {
               float o = due(k, 0);                         // the housing slides out first
               m.box(-1.5F, -1.4F, -1, 1.5F, 3.6F, 0.4F + 1.2F * o, 0.85F, Mech.DARK);
               m.box(-0.9F, -1.9F, -0.4F, 0.9F, 0.8F, 0.9F + 1.2F * o, 0.9F, paint.trim());
               m.lamp(-0.35F, 1.2F, 0.6F + 1.2F * o, 0.35F, 3, 0.75F + 1.2F * o, paint.glow(), o * pulse);
            }
            pose.translate(0, 0, 1.4F / 16);
            w.wing(m, glow, pose, side, k, partial, age, paint, pulse, push);
            pose.popPose();
         }
      }
   }

   /** From here on y runs out along the wing, z is behind, and x across it: {@code side} times x is the leading edge. */
   private void wing(Mech m, VertexConsumer glow, PoseStack pose, int side, float k, float partial, float age, Mech.Paint paint, float pulse, float push) {
      float arm = due(k, 0.1F), hand = due(k, 0.4F);
      float b = Mth.lerp(partial, beatOld, beat), turn = Mth.lerp(partial, bankOld, bank) * side;
      float flap = Mth.lerp(partial, liftOld, lift) + Mth.sin(b) * (0.07F + 0.1F * (1 - push)) - turn * 0.2F;
      float swept = Mth.lerp(partial, sweepOld, sweep) + turn * 0.16F;
      // folded: the arm points up along the spine and the hand lies back down on it
      pose.mulPose(Axis.YP.rotation(-side * (flap * arm + 1.1F * (1 - arm))));
      pose.mulPose(Axis.ZP.rotation(side * (-Mth.HALF_PI + Mth.lerp(arm, -1.35F, swept - 0.5F))));
      float in = INNER * (0.45F + 0.55F * arm), out = OUTER * (0.4F + 0.6F * hand);
      part(m, glow, pose, side, k, 0, in, age, paint, pulse, push);
      pose.translate(0, in / 16, 0);
      pose.mulPose(Axis.XP.rotation(Mth.sin(b - 0.8F) * 0.12F * hand));
      pose.mulPose(Axis.ZP.rotation(side * Mth.lerp(hand, 2.85F, 0.42F + 0.32F * push)));
      part(m, glow, pose, side, k, 1, out, age, paint, pulse, push);
   }

   private void part(Mech m, VertexConsumer glow, PoseStack pose, int side, float k, int bone, float l, float age, Mech.Paint paint, float pulse, float push) {
      switch (kind) {
         case BLADE -> blade(m, pose, side, k, bone, l, paint, pulse, age, push);
         case JET -> jet(m, glow, pose, side, k, bone, l, paint, pulse, age, push);
         case LIGHT -> light(m, glow, pose, side, k, bone, l, paint, pulse, age, push);
         case NANO -> nano(m, side, k, bone, l, paint, pulse, age);
         default -> {
         }
      }
   }

   private static void spar(Mech m, float l, float thick, Mech.Paint paint, float pulse, int side) {
      m.box(-thick - 0.25F, -thick, -thick - 0.25F, thick + 0.25F, thick, thick + 0.25F, 1, Mech.DARK);
      m.lamp(-0.4F, -0.4F, thick + 0.1F, 0.4F, 0.4F, thick + 0.4F, paint.glow(), pulse);
      m.box(-thick, thick * 0.8F, -thick, thick, l, thick, 0.7F, paint.main());
      m.box(side * thick - 0.3F, 1, -thick * 0.5F, side * thick + 0.3F, l * 0.9F, thick * 0.5F, 0.6F, paint.trim());
   }

   /** Steel feathers that fan out one after another, each on a pin of its own. */
   private static void blade(Mech m, PoseStack pose, int side, float k, int bone, float l, Mech.Paint paint, float pulse, float age, float push) {
      spar(m, l, bone == 0 ? 0.95F : 0.75F, paint, pulse, side);
      int n = bone == 0 ? 3 : 5;
      for (int i = 0; i < n; i++) {
         float at = (i + 0.8F) / n, order = 0.35F + 0.4F * (bone == 0 ? at * 0.5F : 0.5F + at * 0.5F), o = due(k, order);
         if (o <= 0) {
            continue;
         }
         // by the body they hang straight back, at the tip they carry on outwards
         float fan = bone == 0 ? 1.62F - 0.2F * at : 1.4F - 1.22F * at * at;
         float flutter = Mth.sin(age * (0.35F + push) + i * 1.1F + bone * 2) * 0.025F * (0.5F + push);
         float size = (bone == 0 ? 9 + 2.5F * at : 11.5F + 3 * at) * (0.3F + 0.7F * o);
         pose.pushPose();
         pose.translate(0, l * at / 16, (i % 2 == 0 ? 0.28F : -0.28F) / 16);
         pose.mulPose(Axis.ZP.rotation(side * (fan * o + 0.1F * (1 - o)) + side * flutter));
         m.box(-0.55F, -0.5F, -0.5F, 0.55F, 1.3F, 0.5F, 1, Mech.DARK);
         m.box(-1.45F, 0.6F, -0.22F, 1.45F, size, 0.22F, 0.12F, i % 2 == 0 ? paint.main() : Mech.STEEL);
         m.box(side * 0.9F - 0.32F, 1, -0.3F, side * 0.9F + 0.32F, size * 0.62F, 0.3F, 0.3F, paint.trim());
         m.lamp(-0.14F, 1.6F, 0.1F, 0.14F, size * 0.72F, 0.32F, paint.glow(), o * pulse * (0.55F + 0.45F * push));
         pose.popPose();
      }
   }

   /** A short thick delta with an engine at the elbow and a flap that works. */
   private static void jet(Mech m, VertexConsumer fire, PoseStack pose, int side, float k, int bone, float l, Mech.Paint paint, float pulse, float age, float push) {
      float o = due(k, bone == 0 ? 0.35F : 0.6F);
      if (fire != null) {
         if (bone == 0 && k > 0.85F) {                      // out of the pod, back past the trailing edge
            pose.pushPose();
            pose.translate(-side * 7.2F / 16, l * 0.92F / 16, 0.9F / 16);
            pose.mulPose(Axis.ZP.rotation(side * Mth.HALF_PI));
            Draw.fire(fire, pose, 0.085F, 0.2F + 0.75F * push, Draw.OUTER, 0.6F, age, side * 2.2F, 0.6F);
            Draw.fire(fire, pose, 0.06F, 0.14F + 0.45F * push, Draw.BASE, 1, age * 1.4F, side * 3.1F, 0.25F);
            pose.popPose();
         }
         return;
      }
      spar(m, l * (bone == 0 ? 1 : 0.8F), bone == 0 ? 1.1F : 0.8F, paint, pulse, side);
      float chord = (bone == 0 ? 7.4F : 5.6F) * o, a = -side * chord;
      for (int i = 0; i < 3; i++) {                         // three slabs, each a little shorter than the last
         float from = a * i / 3, to = a * (i + 1) / 3, far = l * (bone == 0 ? 1 : 0.86F) * (1 - (bone == 0 ? 0.03F : 0.2F) * i);
         m.box(Math.min(from, to), 0.8F, -0.55F + i * 0.1F, Math.max(from, to), far, 0.55F - i * 0.1F, 0.96F, i == 1 ? paint.trim() : paint.main());
      }
      pose.pushPose();
      pose.translate(a / 16, 0, 0);
      pose.mulPose(Axis.YP.rotation(side * (0.16F * Mth.sin(age * 0.16F + bone) + 0.12F)));
      float flap = -side * 1.7F * o;
      m.box(Math.min(0, flap), 1.4F, -0.24F, Math.max(0, flap), l * 0.74F, 0.24F, 1, Mech.DARK);
      pose.popPose();
      m.lamp(-0.2F, l * 0.2F, 0.5F, 0.2F, l * 0.8F, 0.75F, paint.glow(), o * pulse);
      if (bone == 0) {
         pose.pushPose();
         pose.translate(side * 1.6F * o / 16, l * 0.92F / 16, 0.9F / 16);
         pose.mulPose(Axis.ZP.rotation(side * Mth.HALF_PI));
         m.box(-1.45F, 0, -1.45F, 1.45F, 6.4F * o, 1.45F, 0.95F, paint.main());
         m.box(-1.2F, 6 * o, -1.2F, 1.2F, 8.4F * o, 1.2F, 0.8F, Mech.DARK);
         m.lamp(-0.85F, 8.3F * o, -0.85F, 0.85F, 8.6F * o, 0.85F, 0xFFFFA050, o * (0.35F + 0.65F * push));
         m.lamp(-1.5F, 1.2F, -0.4F, 1.5F, 1.8F, 0.4F, paint.glow(), o * pulse);
         pose.popPose();
      } else {
         m.box(side * 0.2F - 0.35F, l * 0.76F, -2.6F * o, side * 0.2F + 0.35F, l * 0.86F, 2.6F * o, 1, paint.trim());
      }
   }

   /** Nothing solid but the joints: feathers of light with sparks running out along them. */
   private static void light(Mech m, VertexConsumer glow, PoseStack pose, int side, float k, int bone, float l, Mech.Paint paint, float pulse, float age, float push) {
      if (m != null) {
         m.box(-0.8F, -0.8F, -0.8F, 0.8F, bone == 0 ? 2.6F : 1.2F, 0.8F, 0.8F, bone == 0 ? paint.main() : Mech.STEEL);
         m.lamp(-0.45F, -0.45F, 0.6F, 0.45F, 0.45F, 0.95F, paint.glow(), pulse);
         return;
      }
      int rgb = paint.glow() & 0xFFFFFF;
      float o = due(k, bone == 0 ? 0.2F : 0.45F);
      Shapes.edge(glow, pose, Vec3.ZERO, new Vec3(0, l / 16 * o, 0), age, rgb, 0.9F * o);
      int n = bone == 0 ? 4 : 6;
      for (int i = 0; i < n; i++) {
         float at = (i + 0.6F) / n, due = due(k, 0.35F + 0.45F * (bone == 0 ? at * 0.5F : 0.5F + at * 0.5F));
         if (due <= 0) {
            continue;
         }
         double fan = side * (Math.PI / 2 + (bone == 0 ? 1.62F - 0.2F * at : 1.45F - 1.25F * at * at) + 0.03F * Mth.sin(age * 0.18F + i));
         float size = (bone == 0 ? 0.6F + 0.14F * at : 0.76F + 0.24F * at) * due, a = due * (0.8F + 0.2F * Mth.sin(age * 0.25F - i * 0.7F - bone * 3)) * (0.8F + 0.2F * push);
         Vec3 from = new Vec3(0, l * at / 16 * o, 0), way = side > 0 ? new Vec3(Math.cos(fan), Math.sin(fan), 0) : new Vec3(-Math.cos(-fan), Math.sin(-fan), 0), to = from.add(way.scale(size));
         Draw.beam(glow, pose, from, from.lerp(to, 0.55), 0.055F, rgb, 0.11F * a);
         Draw.beam(glow, pose, from, from.lerp(to, 0.82), 0.032F, rgb, 0.26F * a);
         Draw.beam(glow, pose, from, to, 0.009F, 0xFFFFFF, 0.7F * a);
         float run = (age * (0.03F + 0.05F * push) + i * 0.37F + bone * 0.21F) % 1;
         Vec3 spark = from.lerp(to, run);
         pose.pushPose();
         pose.translate(spark.x, spark.y, spark.z);
         Draw.orb(glow, pose, 0.035F, 0xFFFFFF, (1 - run) * a);
         pose.popPose();
      }
   }

   /** Little plates that come flying up out of the back and settle into a wing, always moving a little. */
   private static void nano(Mech m, int side, float k, int bone, float l, Mech.Paint paint, float pulse, float age) {
      m.box(-0.7F, -0.7F, -0.7F, 0.7F, l * Mth.clamp(k * 2, 0, 1), 0.7F, 0.5F, Mech.DARK);
      int rows = 7;
      for (int r = 0; r < rows; r++) {
         float at = (r + 0.5F) / rows, span = (bone + at) / 2;
         int wide = bone == 0 ? 4 : Math.max(1, Math.round(5 * (1 - at * 0.85F)));
         for (int c = 0; c < wide; c++) {
            float seed = Mth.frac(Mth.sin((r * 7 + c * 13 + bone * 31) * 12.9898F) * 43758.547F);
            float t = Mth.clamp((k * 1.75F - span * 0.55F - c * 0.05F - seed * 0.1F) / 0.4F, 0, 1), away = (1 - t) * (1 - t);
            if (t <= 0) {
               continue;
            }
            float ripple = 0.22F * Mth.sin(age * 0.22F - span * 7 + c * 0.6F), s = 1.12F * (0.35F + 0.65F * t);
            float x = -side * (0.5F + c * 1.95F + (r % 2) * 0.5F) * (1 - away) , y = at * l * (1 - away * 0.8F), z = ripple + away * 5 * (seed - 0.2F);
            m.box(x - s, y - s * 0.95F, z - 0.3F, x + s, y + s * 0.95F, z + 0.3F, 0.72F, seed > 0.78F ? paint.trim() : seed < 0.12F ? Mech.STEEL : paint.main());
            float wave = Math.max(0, Mth.sin(age * 0.12F - span * 6 - c * 0.4F));
            m.lamp(x - s * 0.8F, y + s * 0.8F, z - 0.1F, x + s * 0.8F, y + s * 1.05F, z + 0.1F, paint.glow(), Math.max(away, 0.15F + 0.75F * wave * wave * wave) * pulse);
         }
      }
   }
}
