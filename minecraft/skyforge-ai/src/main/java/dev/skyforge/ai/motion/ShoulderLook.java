package dev.skyforge.ai.motion;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.math.Axis;
import dev.skyforge.ai.arms.Guns;
import dev.skyforge.ai.arms.Shoulder;
import dev.skyforge.ai.gear.Stance;
import dev.skyforge.client.ClientState;
import dev.skyforge.net.BeamPayload;
import dev.skyforge.registry.ModContent;
import dev.skyforge.suit.NanoForm;
import dev.skyforge.suit.SuitHelper;
import java.util.HashMap;
import java.util.Map;
import net.minecraft.client.Minecraft;
import net.minecraft.client.model.HumanoidModel;
import net.minecraft.client.renderer.MultiBufferSource;
import net.minecraft.client.renderer.entity.RenderLayerParent;
import net.minecraft.client.renderer.entity.layers.RenderLayer;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.phys.Vec3;
import org.joml.Vector3f;

/**
 * The machinery on the shoulder. A hatch on the back opens, an arm carries the weapon up and over, its barrel runs out and its eye comes on; then it turns to
 * whatever it is shooting at, and looks about when there is nothing. Missile racks sit on both sides and show what is left in them.
 */
public final class ShoulderLook<T extends LivingEntity, M extends HumanoidModel<T>> extends RenderLayer<T, M> {
   /** The menu is showing it: out, even if there is nothing to shoot at. */
   public static boolean shown;
   private static final int TUBES = 6;
   private static final Map<Integer, Gear> ALL = new HashMap<>();

   private static final class Gear {
      Shoulder.Kind kind = Shoulder.Kind.NONE;
      float out, outOld, doors, doorsOld, yaw, yawOld, pitch, pitchOld, back, backOld, spin, spinOld, hot;
      int since = 1000, tube;
      final float[] shot = new float[2 * TUBES];
      Vec3 at;
   }

   ShoulderLook(RenderLayerParent<T, M> parent) {
      super(parent);
   }

   static void clear() {
      ALL.clear();
   }

   /** One of its lines through the air; draws and sounds like a small version of the blasters'. */
   static boolean fired(Player p, BeamPayload b) {
      Shoulder.Kind k = Shoulder.Kind.of(b.width());
      if (k == null) {
         return false;
      }
      if (p != null) {
         Gear g = ALL.computeIfAbsent(p.getId(), i -> new Gear());
         g.at = b.to();
         g.since = 0;
         g.back = k == Shoulder.Kind.CANNON ? 2.6F : k == Shoulder.Kind.TURRET ? 0.6F : 1.3F;
         g.hot = Math.min(1, g.hot + (k == Shoulder.Kind.CANNON ? 0.6F : 0.08F));
      }
      return true;
   }

   /** A missile has left: the next tube in the row is empty. */
   static void launched(LivingEntity e) {
      Gear g = ALL.get(e.getId());
      if (g != null && g.kind == Shoulder.Kind.MISSILES) {
         g.since = 0;
         g.shot[g.tube++ % g.shot.length] = 1;
         g.back = 1.6F;
         g.out = Math.max(g.out, 0.7F);
         g.doors = 1;
      }
   }

   static void tick(Minecraft mc) {
      ALL.keySet().removeIf(id -> mc.level.getEntity(id) == null);
      for (Player p : mc.level.players()) {
         Shoulder.Kind want = SuitHelper.powered(p) && p.isAlive() ? Shoulder.Kind.values()[Guns.shoulder(p)] : Shoulder.Kind.NONE;
         if (want == Shoulder.Kind.NONE && !ALL.containsKey(p.getId())) {
            continue;
         }
         move(mc, p, ALL.computeIfAbsent(p.getId(), i -> new Gear()), want);
      }
   }

   private static void move(Minecraft mc, Player p, Gear g, Shoulder.Kind want) {
      g.outOld = g.out;
      g.doorsOld = g.doors;
      g.yawOld = g.yaw;
      g.pitchOld = g.pitch;
      g.backOld = g.back;
      g.spinOld = g.spin;
      g.since++;
      g.back *= 0.74F;
      g.hot *= 0.97F;
      var pose = ClientState.POSES.get(p.getId());
      Stance.Shape shape = Stance.shape(p);
      // other things that sit on the shoulders, and a suit that is trying not to be seen, go first
      boolean room = shape != Stance.Shape.ASSAULT && shape != Stance.Shape.SIEGE && shape != Stance.Shape.STEALTH && (pose == null || pose.form() != NanoForm.PODS.ordinal());
      boolean here = want == g.kind && room, busy = g.since < 90 || shown && p == mc.player;
      boolean locked = p == mc.player && ClientState.status.targetId() >= 0;
      float was = g.out, goal = here && g.kind != Shoulder.Kind.NONE ? g.kind != Shoulder.Kind.MISSILES || busy || locked ? 1 : 0.34F : 0;
      g.out = g.out < goal ? Math.min(goal, g.out + 0.05F) : Math.max(goal, g.out - 0.05F);
      if (was == 0 && g.out > 0) {
         Motion.sound(p, SoundEvents.IRON_TRAPDOOR_OPEN, 0.35F, 1.3F);
         Motion.sound(p, ModContent.SERVO.get(), 0.45F, 1.1F);
      } else if (was < 1 && g.out == 1) {
         Motion.sound(p, SoundEvents.IRON_TRAPDOOR_CLOSE, 0.35F, 1.7F);
      } else if (was == 1 && g.out < 1) {
         Motion.sound(p, ModContent.SERVO.get(), 0.4F, 0.9F);
      }
      if (want != g.kind && g.out == 0) {
         g.kind = want;
      }
      g.doors += ((g.out > 0.9F ? 1 : 0) - g.doors) * 0.3F;
      // where it points, from the body it stands on
      float yaw, pitch;
      if (g.since < 30 && g.at != null) {
         Vec3 way = g.at.subtract(Shoulder.from(p, 1));
         yaw = Mth.wrapDegrees((float)Math.toDegrees(Math.atan2(-way.x, way.z)) - p.yBodyRot);
         pitch = (float)-Math.toDegrees(Math.atan2(way.y, way.horizontalDistance()));
      } else {                                                          // keeps watch: a look to one side, a look to the other, each held a moment
         float sweep = Mth.sin(p.tickCount * 0.035F);
         yaw = Mth.clamp(sweep * 1.7F, -1, 1) * 48;
         pitch = 4 + 6 * Mth.sin(p.tickCount * 0.021F);
      }
      float quick = g.since < 30 ? 0.55F : 0.12F;
      g.yaw += Mth.wrapDegrees(yaw - g.yaw) * quick;
      g.pitch += (Mth.clamp(pitch, -70, 70) - g.pitch) * quick;
      g.spin += g.since < 8 ? 0.9F : 0.04F;
      if (g.spin > 1000) {
         g.spin -= 1000;
         g.spinOld -= 1000;
      }
      // your own racks follow the real count; other people's fill up again by themselves
      int have = p == mc.player && SuitHelper.active(p) != null ? Math.round(g.shot.length * ClientState.status.missiles() / (float)Math.max(1, SuitHelper.active(p).missiles)) : -1;
      for (int i = 0; i < g.shot.length; i++) {
         boolean gone = have >= 0 && i < g.shot.length - have;
         g.shot[i] = gone ? Math.min(1, g.shot[i] + 0.34F) : Math.max(0, g.shot[i] - 0.05F);
      }
      if (g.hot > 0.4F && p.tickCount % 5 == 0) {
         Puffs.add(Shoulder.from(p, 1).add(0, 0.25, 0), new Vec3(0, 0.05, 0), 0.01F, 0.03F, 0.15F, 12, 0, 0.9F, 0.35F);
      }
   }

   private static float due(float k, float a, float b) {
      k = Mth.clamp((k - a) / (b - a), 0, 1);
      return k * k * (3 - 2 * k);
   }

   @Override
   public void render(PoseStack pose, MultiBufferSource buffers, int light, T e, float limbSwing, float limbAmount, float partial, float age, float headYaw, float headPitch) {
      Gear g = e instanceof Player && !e.isInvisible() ? ALL.get(e.getId()) : null;
      float out = g == null ? 0 : Mth.lerp(partial, g.outOld, g.out);
      if (out <= 0 || g.kind == Shoulder.Kind.NONE) {
         return;
      }
      Mech.Paint paint = Mech.paint(e);
      int side = SuitHelper.leftHanded(e) ? -1 : 1;                      // in the model's own space the left shoulder is at +x
      for (int round = 0; round < 2; round++) {
         Mech m = new Mech(pose, buffers, light, round == 1);
         pose.pushPose();
         getParentModel().body.translateAndRotate(pose);
         if (g.kind == Shoulder.Kind.MISSILES) {
            rack(m, pose, g, paint, out, partial, -1);
            rack(m, pose, g, paint, out, partial, 1);
         } else {
            turret(m, pose, g, paint, out, partial, age, side);
         }
         pose.popPose();
      }
   }

   private static void at(PoseStack pose, float x, float y, float z) {
      pose.pushPose();
      pose.translate(x / 16, y / 16, z / 16);
   }

   /** Hatch, arm, collar, head: the same carriage for each, with something different on top. */
   private static void turret(Mech m, PoseStack pose, Gear g, Mech.Paint paint, float out, float partial, float age, int side) {
      float hatch = due(out, 0, 0.25F), lift = due(out, 0.15F, 0.6F), run = due(out, 0.5F, 0.85F), eye = due(out, 0.85F, 1), back = Mth.lerp(partial, g.backOld, g.back);
      at(pose, side * 3.4F, 2.6F, 2.5F);                                 // the hatch on the shoulder blade
      pose.mulPose(Axis.YP.rotation(side * 1.1F * hatch));
      m.box(-1.5F, -1.6F, 0, 1.5F, 2.2F, 0.5F, 0.9F, paint.main());
      m.lamp(-0.9F, 1.3F, 0.45F, 0.9F, 1.6F, 0.6F, paint.glow(), hatch);
      pose.popPose();
      // up from behind, over the top, and down onto the shoulder
      float x = side * Mth.lerp(lift, 3.2F, 6.6F), y = Mth.lerp(lift, 3, -4.2F) - Mth.sin(lift * Mth.PI) * 1.4F, z = Mth.lerp(lift, 3.2F, 0.4F);
      m.piston(new Vector3f(side * 3.2F / 16, 2.6F / 16, 2.6F / 16), new Vector3f(x / 16, (y + 1) / 16, z / 16), new Vector3f(0, 0, 1), 3.2F, 0.45F);
      at(pose, x, y, z);
      pose.scale(1.4F, 1.4F, 1.4F);
      m.box(-1.1F, 0.5F, -1.1F, 1.1F, 1.6F, 1.1F, 0.8F, Mech.DARK);
      float yaw = Mth.rotLerp(partial, g.yawOld, g.yaw) * eye, pitch = Mth.lerp(partial, g.pitchOld, g.pitch) * eye + (1 - lift) * 70;
      pose.mulPose(Axis.YP.rotationDegrees(yaw));
      m.box(-1.35F, 0.1F, -0.5F, -0.9F, -1.6F + 0.4F, 0.5F, 1, paint.trim());
      m.box(0.9F, 0.1F, -0.5F, 1.35F, -1.6F + 0.4F, 0.5F, 1, paint.trim());
      pose.translate(0, -1.1F / 16, 0);
      pose.mulPose(Axis.XP.rotationDegrees(pitch));
      pose.mulPose(Axis.XP.rotationDegrees(-90));                        // from here on y runs to the muzzle
      float glow = 0.55F + 0.45F * Mth.sin(age * 0.12F);
      int hot = 0xFF000000 | Jets.mix(paint.glow() & 0xFFFFFF, 0xFF7A20, g.hot * 0.8F);
      boolean big = g.kind == Shoulder.Kind.CANNON;
      float w = big ? 1.15F : 0.85F;
      m.box(-w, -2.2F, -w, w, 1.5F, w, 0.92F, paint.main());
      m.box(-w * 0.6F, -2.6F, -w * 0.6F, w * 0.6F, -2, w * 0.6F, 0.7F, Mech.DARK);
      m.lamp(-w - 0.08F, -1.5F, -0.2F, w + 0.08F, 0.8F, 0.2F, hot, glow * eye);
      pose.pushPose();                                                   // the eye, on a stalk that swings up
      pose.translate(w / 16, 0.4F / 16, w * 0.6F / 16);
      pose.mulPose(Axis.YP.rotation(-1.5F * (1 - eye)));
      m.box(0, -0.6F, -0.35F, 0.7F, 0.9F, 0.35F, 0.9F, Mech.DARK);
      m.lamp(0.12F, 0.8F, -0.22F, 0.58F, 1, 0.22F, g.since < 30 ? 0xFFFF3A30 : paint.glow(), eye);
      pose.popPose();
      pose.translate(0, -back / 16, 0);
      switch (g.kind) {
         case CANNON -> {
            m.box(-0.85F, 1.2F, -0.85F, 0.85F, 1.8F + 2.2F * run, 0.85F, 1, Mech.STEEL);
            m.box(-0.6F, 1.6F + run, -0.6F, 0.6F, 2 + 4.6F * run, 0.6F, 1, 0xFFC8D0DA);
            m.box(-0.95F, 1.9F + 3.6F * run, -0.95F, 0.95F, 2.3F + 5 * run, 0.95F, 0.9F, paint.trim());
            m.lamp(-0.5F, 2.25F + 4.9F * run, -0.5F, 0.5F, 2.4F + 5.1F * run, 0.5F, hot, eye * (0.6F + Mth.clamp(back, 0, 1)));
         }
         case TURRET -> {
            pose.mulPose(Axis.YP.rotation(Mth.lerp(partial, g.spinOld, g.spin)));
            m.box(-0.75F, 1.2F, -0.75F, 0.75F, 2, 0.75F, 1, paint.trim());
            for (int i = 0; i < 3; i++) {
               pose.pushPose();
               pose.mulPose(Axis.YP.rotationDegrees(i * 120));
               m.box(-0.24F, 1.8F, 0.3F, 0.24F, 2 + 3.6F * run, 0.78F, 1, 0xFFC8D0DA);
               m.lamp(-0.15F, 1.95F + 3.6F * run, 0.39F, 0.15F, 2.1F + 3.6F * run, 0.69F, hot, eye * (0.5F + Mth.clamp(back * 2, 0, 1)));
               pose.popPose();
            }
            m.box(-0.85F, 3 + 1.2F * run, -0.85F, 0.85F, 3.4F + 1.2F * run, 0.85F, 1, Mech.DARK);
         }
         case INTERCEPTOR -> {                                          // no barrel: a dish of four petals round a lens
            for (int i = 0; i < 4; i++) {
               pose.pushPose();
               pose.mulPose(Axis.YP.rotationDegrees(45 + i * 90));
               pose.translate(0, 1.4F / 16, 0.6F / 16);
               pose.mulPose(Axis.XP.rotation(1.0F * run));
               m.box(-0.75F, 0, -0.12F, 0.75F, 2.1F, 0.12F, 0.7F, i % 2 == 0 ? paint.main() : paint.trim());
               m.lamp(-0.3F, 0.4F, -0.2F, 0.3F, 1.7F, -0.1F, hot, eye * glow);
               pose.popPose();
            }
            m.lamp(-0.4F, 1.4F, -0.4F, 0.4F, 2.1F + 0.6F * run, 0.4F, hot, eye * (0.7F + Mth.clamp(back, 0, 1)));
         }
         default -> {
            m.box(-0.5F, 1.3F, -0.5F, 0.5F, 1.9F + 1.6F * run, 0.5F, 1, Mech.DARK);
            m.box(-0.33F, 1.6F + run, -0.33F, 0.33F, 2 + 4 * run, 0.33F, 1, 0xFFC8D0DA);
            m.box(-0.5F, 2 + 3.2F * run, -0.5F, 0.5F, 2.2F + 4.1F * run, 0.5F, 0.85F, paint.main());
            m.lamp(-0.25F, 2.15F + 4 * run, -0.25F, 0.25F, 2.3F + 4.2F * run, 0.25F, hot, eye * (0.6F + Mth.clamp(back, 0, 1)));
         }
      }
      pose.popPose();
   }

   /** Back panel, a housing that turns over the shoulder, its lid in two halves, and six tubes that slide forward one by one. */
   private static void rack(Mech m, PoseStack pose, Gear g, Mech.Paint paint, float out, float partial, int side) {
      float hatch = due(out, 0, 0.2F), turn = due(out, 0.34F, 0.75F), doors = Mth.lerp(partial, g.doorsOld, g.doors), back = Mth.lerp(partial, g.backOld, g.back);
      at(pose, side * 2.2F, 2, 2.5F);
      pose.mulPose(Axis.YP.rotation(side * 0.9F * hatch));
      m.box(-1.6F, -1.4F, 0, 1.6F, 3.4F, 0.5F, 0.9F, paint.main());
      pose.popPose();
      // folded it lies flat against the back; then it swings up and over onto the shoulder
      at(pose, side * Mth.lerp(turn, 3.4F, 6.9F), Mth.lerp(turn, 2.2F, -4), Mth.lerp(turn, 3.6F, 0.8F));
      pose.scale(1.2F, 1.2F, 1.2F);
      pose.mulPose(Axis.XP.rotationDegrees(Mth.lerp(turn, 0, -90)));     // y runs to the front once it is up
      pose.translate(0, -back * 0.5F / 16, 0);
      m.box(-1.7F, -2.4F, -1.3F, 1.7F, 1.9F, 1.3F, 1, paint.main());
      m.box(-1.9F, -1.4F, -0.5F, 1.9F, 0.7F, 0.5F, 1, paint.trim());
      m.box(-1.2F, -2.9F, -0.9F, 1.2F, -2.3F, 0.9F, 0.8F, Mech.DARK);
      m.lamp(-1.98F, -1, -0.15F, 1.98F, 0.3F, 0.15F, paint.glow(), 0.4F + 0.6F * doors);
      for (int i = 0; i < TUBES; i++) {
         float x = (i % 3 - 1) * 1.05F, z = (i / 3 * 2 - 1) * 0.6F, mine = due(doors * 1.6F - i * 0.1F, 0.1F, 1), gone = g.shot[(side < 0 ? 0 : 1) + i * 2];
         m.box(x - 0.45F, 1.2F, z - 0.45F, x + 0.45F, 1.95F + 0.9F * mine, z + 0.45F, 1, Mech.DARK);
         if (gone < 0.95F) {                                            // the nose of the one inside; a new one slides up when it is reloaded
            m.box(x - 0.3F, 1.3F, z - 0.3F, x + 0.3F, 2 + 1.25F * mine * (1 - gone), z + 0.3F, 0.35F, 0xFFD8402E);
            m.lamp(x - 0.12F, 1.9F + 1.1F * mine * (1 - gone), z - 0.12F, x + 0.12F, 2.05F + 1.25F * mine * (1 - gone), z + 0.12F, 0xFFFFC060, mine);
         } else {
            m.lamp(x - 0.25F, 1.96F + 0.9F * mine, z - 0.25F, x + 0.25F, 2 + 0.9F * mine, z + 0.25F, 0xFFFF5A18, 0.6F * Mth.clamp(back, 0, 1));
         }
      }
      for (int s = -1; s <= 1; s += 2) {                                // the lid
         pose.pushPose();
         pose.translate(s * 1.7F / 16, 1.9F / 16, 0);
         pose.mulPose(Axis.ZP.rotation(-s * (1.57F - 2.2F * doors) + s * 1.57F));
         pose.mulPose(Axis.ZP.rotation(s * 1.57F * 0));
         m.box(Math.min(0, -s * 1.7F), 0, -1.3F, Math.max(0, -s * 1.7F), 0.3F, 1.3F, 1, paint.trim());
         pose.popPose();
      }
      pose.popPose();
   }
}
