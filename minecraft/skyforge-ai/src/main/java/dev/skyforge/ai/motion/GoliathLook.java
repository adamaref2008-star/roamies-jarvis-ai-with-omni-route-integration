package dev.skyforge.ai.motion;

import com.google.gson.JsonObject;
import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.math.Axis;
import dev.skyforge.ai.gear.Goliath;
import dev.skyforge.ai.view.Look;
import dev.skyforge.client.gfx.Gfx;
import java.util.HashMap;
import java.util.Map;
import net.minecraft.client.Minecraft;
import net.minecraft.client.model.HumanoidModel;
import net.minecraft.client.model.geom.ModelPart;
import net.minecraft.client.renderer.MultiBufferSource;
import net.minecraft.client.renderer.texture.OverlayTexture;
import net.minecraft.core.BlockPos;
import net.minecraft.core.particles.BlockParticleOption;
import net.minecraft.core.particles.ParticleTypes;
import net.minecraft.sounds.SoundEvent;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.sounds.SoundSource;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.Pose;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.level.ClipContext;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.HitResult;
import net.minecraft.world.phys.Vec3;
import org.joml.Matrix4f;
import org.joml.Vector3f;

/**
 * The Goliath Frame as you see it. It has a skeleton of its own: feet that stay where they are planted until the body has left them behind,
 * knees and elbows worked out from there, arms that follow the wearer's. Each part flies in from outside and locks in its turn.
 */
public final class GoliathLook {
   private static final int STEP = 7, OPEN = 48, BLOW = 12, STOMP = 16, THROW = 10;
   private static final float LIFT = 0.66F, THIGH = 0.86F, SHIN = 0.82F, UPPER = 0.74F, FORE = 0.76F, ANKLE = 0.2F;
   /** When each group of parts comes, 0 to 1. */
   private static final float FEET = 0, SHINS = 0.1F, THIGHS = 0.22F, HIPS = 0.32F, SPINE = 0.42F, YOKE = 0.54F, UPPERS = 0.64F, FORES = 0.74F, FISTS = 0.84F, CAGE = 0.92F, LIVE = 1;
   private static final float[] LOCKS = {FEET, SHINS, THIGHS, HIPS, SPINE, YOKE, UPPERS, FORES, FISTS, CAGE};
   private static final Map<Integer, GoliathLook> ALL = new HashMap<>();

   private float open, openOld, dip, dipOld, held, heldOld, ground = 1, groundOld = 1;
   private int fall = -1, blow, arm, stomp, toss, hold, holding = -1;
   private boolean swung;
   private BlockState load;
   private final int[] step = new int[2];
   private final Vec3[] foot = new Vec3[2], left = new Vec3[2];

   private GoliathLook() {
   }

   static void clear() {
      ALL.clear();
   }

   public static void told(JsonObject o) {
      Minecraft mc = Minecraft.getInstance();
      GoliathLook g = ALL.get(o.get("who").getAsInt());
      if (mc.level == null || !(mc.level.getEntity(o.get("who").getAsInt()) instanceof Player p)) {
         return;
      }
      int at = o.get("at").getAsInt();
      switch (o.get("what").getAsString()) {
         case "slam" -> slam(mc, p, at / 10F);
         case "fall" -> {
            if (g != null) {
               g.fall = 0;
            }
         }
         case "stomp" -> {
            if (g != null) {
               g.stomp = STOMP;
            }
         }
         case "throw" -> {
            if (g != null) {
               g.toss = THROW;
               g.hold = 0;
            }
         }
         case "hold" -> {
            if (g != null) {
               g.hold = 14;
               g.holding = at;
            }
         }
         default -> {
         }
      }
   }

   /** How far the wearer hangs above the ground, in blocks. */
   static float lift(Player p, float partial) {
      GoliathLook g = ALL.get(p.getId());
      if (g == null || g.fall >= 0 || p.getPose() != Pose.STANDING && p.getPose() != Pose.CROUCHING) {
         return 0;
      }
      return (LIFT * ease(due(Mth.lerp(partial, g.openOld, g.open), THIGHS)) - Mth.lerp(partial, g.dipOld, g.dip)) * p.getScale();
   }

   /** Strapped in, the wearer's own legs only go along a little with the frame's. */
   public static void ride(HumanoidModel<?> m, Player p) {
      GoliathLook g = ALL.get(p.getId());
      if (g == null || g.fall >= 0) {
         return;
      }
      float k = 1 - 0.78F * ease(g.open * 2);
      m.rightLeg.xRot *= k;
      m.leftLeg.xRot *= k;
   }

   static void tick(Minecraft mc) {
      ALL.keySet().removeIf(id -> mc.level.getEntity(id) == null);
      for (Player p : mc.level.players()) {
         boolean on = Goliath.on(p);
         GoliathLook g = ALL.get(p.getId());
         if (g == null) {
            if (!on) {
               continue;
            }
            ALL.put(p.getId(), g = new GoliathLook());
         }
         g.move(mc, p, on);
         if (!on && (g.open <= 0 || g.fall > 30)) {
            ALL.remove(p.getId());
         }
      }
   }

   private void move(Minecraft mc, Player p, boolean on) {
      openOld = open;
      dipOld = dip;
      heldOld = held;
      groundOld = ground;
      if (on) {
         fall = -1;
      }
      if (fall >= 0) {
         fall++;
         return;
      }
      float before = open;
      open = Mth.clamp(open + (on ? 1F / OPEN : -1F / 24), 0, 1);
      for (float lock : LOCKS) {
         float at = (0.62F + lock * 0.8F) / 1.8F;               // the moment due() reaches its overshoot
         if (before < at && open >= at) {
            sound(p, SoundEvents.IRON_TRAPDOOR_CLOSE, 0.8F, 0.5F + lock * 0.35F);
            sparks(p, 0.2 + lock * 2.1);
         } else if (before > at && open <= at) {
            sound(p, SoundEvents.IRON_TRAPDOOR_OPEN, 0.6F, 0.6F + lock * 0.3F);
         }
      }
      if (before < 1 && open >= 1) {
         sound(p, SoundEvents.BEACON_POWER_SELECT, 1, 0.6F);
         Shots.ring(p.position().add(0, 0.1, 0), new Vec3(0, 1, 0), Motion.color(p), 0.5F, 3.4F, 14);
      }
      ground += ((p.onGround() ? 1 : 0) - ground) * 0.35F;
      BlockState now = Goliath.load(p);
      if (now != null) {
         load = now;
      }
      hold = Math.max(0, hold - 1);
      if (hold == 0) {
         holding = -1;
      }
      held = Mth.clamp(held + (now != null || holding >= 0 ? 0.16F : -0.2F), 0, 1);
      if (now == null) {
         load = null;
      }
      stomp = Math.max(0, stomp - 1);
      toss = Math.max(0, toss - 1);
      blow = Math.max(0, blow - 1);
      boolean swing = p.swinging && p.swingTime <= 1;
      if (swing && !swung && stomp == 0 && held < 0.1F && toss == 0) {
         blow = BLOW;
         arm ^= 1;
         sound(p, SoundEvents.PISTON_EXTEND, 0.5F, 0.6F);
      }
      swung = swing;
      dip *= 0.72F;
      if (stomp > 0 && stomp > 5) {
         dip += (0.3F - dip) * 0.4F;
      }
      Vec3 going = new Vec3(p.getX() - p.xo, 0, p.getZ() - p.zo).scale(5);
      if (going.lengthSqr() > 0.4) {
         going = going.normalize().scale(0.75);
      }
      float yaw = p.yBodyRot * Mth.DEG_TO_RAD;
      for (int i = 0; i < 2; i++) {
         int side = i == 0 ? 1 : -1;                           // the right leg first, as in a model
         Vec3 home = p.position().add(new Vec3(-Mth.cos(yaw) * side, 0, -Mth.sin(yaw) * side).scale(0.56 * p.getScale())).add(going);
         if (foot[i] == null || foot[i].distanceToSqr(p.position()) > 9) {
            foot[i] = left[i] = home;
         }
         if (!p.onGround()) {
            foot[i] = left[i] = home;                          // nothing to stand on: it is set down again on landing
            step[i] = 0;
         }
         if (step[i] > 0 && --step[i] == 0 && p.onGround() && open > 0.5F) {
            thud(mc, p, foot[i]);
         }
         if (p.onGround() && step[i] == 0 && step[1 - i] < 2 && (foot[i].subtract(home).horizontalDistance() > 0.5 || Math.abs(foot[i].y - p.getY()) > 0.65 && Math.abs(p.getY() - p.yo) < 0.01)) {
            var hit = p.level().clip(new ClipContext(home.add(0, 1, 0), home.add(0, -1, 0), ClipContext.Block.COLLIDER, ClipContext.Fluid.NONE, p));
            left[i] = foot[i];
            foot[i] = hit.getType() == HitResult.Type.MISS ? home : hit.getLocation();
            step[i] = STEP;
         }
      }
   }

   private void thud(Minecraft mc, Player p, Vec3 at) {
      dip = Math.max(dip, 0.055F);
      sound(p, SoundEvents.IRON_GOLEM_STEP, 0.9F, 0.55F);
      sound(p, SoundEvents.PISTON_CONTRACT, 0.16F, 0.7F);
      BlockState under = mc.level.getBlockState(BlockPos.containing(at.x, at.y - 0.2, at.z));
      int n = (int)(5 * Look.much());
      for (int i = 0; i < n && !under.isAir(); i++) {
         double a = p.getRandom().nextDouble() * Math.PI * 2;
         mc.level.addParticle(new BlockParticleOption(ParticleTypes.BLOCK, under), at.x + Math.cos(a) * 0.3, at.y + 0.05, at.z + Math.sin(a) * 0.3, Math.cos(a) * 0.1, 0.1, Math.sin(a) * 0.1);
      }
      if (p == mc.player) {
         dev.skyforge.ai.mixin.Shake.ai$shake(0.12F);
      }
   }

   private static void slam(Minecraft mc, Player p, float wide) {
      Vec3 at = p.position();
      BlockState under = mc.level.getBlockState(BlockPos.containing(at.x, at.y - 0.4, at.z));
      Shots.ring(at.add(0, 0.08, 0), new Vec3(0, 1, 0), Motion.color(p), 0.5F, wide, 12);
      Shots.ring(at.add(0, 0.05, 0), new Vec3(0, 1, 0), 0xFFFFFF, 0.3F, wide * 0.7F, 9);
      int n = (int)(44 * Look.much());
      for (int i = 0; i < n; i++) {
         double a = i * Math.PI * 2 / n, far = 0.8 + p.getRandom().nextDouble() * wide * 0.5;
         if (!under.isAir()) {
            mc.level.addParticle(new BlockParticleOption(ParticleTypes.BLOCK, under), at.x + Math.cos(a) * far, at.y + 0.15, at.z + Math.sin(a) * far, Math.cos(a) * 0.3, 0.45, Math.sin(a) * 0.3);
         }
         if (i % 3 == 0) {
            Puffs.add(at.add(Math.cos(a), 0.15, Math.sin(a)), new Vec3(Math.cos(a) * 0.24, 0.02, Math.sin(a) * 0.24), 0.02F, 0.3F, 0.9F, 24, 0, 0.55F, 0.5F);
         }
      }
      double near = mc.player == null ? 99 : mc.player.distanceTo(p);
      if (near < 16) {
         dev.skyforge.ai.mixin.Shake.ai$shake((float)(1.3 * (1 - near / 16)));
      }
   }

   private static void sparks(Player p, double high) {
      int n = (int)(8 * Look.much());
      for (int i = 0; i < n; i++) {
         double a = p.getRandom().nextDouble() * Math.PI * 2;
         p.level().addParticle(ParticleTypes.ELECTRIC_SPARK, p.getX() + Math.cos(a) * 0.6, p.getY() + high, p.getZ() + Math.sin(a) * 0.6, Math.cos(a) * 0.7, 0.3, Math.sin(a) * 0.7);
      }
   }

   private static void sound(Player p, SoundEvent s, float loud, float pitch) {
      p.level().playLocalSound(p.getX(), p.getY() + 0.6, p.getZ(), s, SoundSource.PLAYERS, loud, pitch, false);
   }

   private static float ease(float k) {
      k = Mth.clamp(k, 0, 1);
      return k * k * (3 - 2 * k);
   }

   /** 0 to 1 with a little overshoot, for parts that come at {@code order}. */
   private static float due(float k, float order) {
      float t = Mth.clamp(k * 1.8F - order * 0.8F, 0, 1), b = t - 1;
      return t <= 0 ? 0 : 1 + 2.2F * b * b * b + 1.2F * b * b;
   }

   /** One drawing of the frame. */
   private final class Pen {
      final Mech m;
      final float k, lost;
      final Mech.Paint paint;
      final Player p;
      int seed;

      Pen(Mech m, float k, float lost, Mech.Paint paint, Player p) {
         this.m = m;
         this.k = k;
         this.lost = lost;
         this.paint = paint;
         this.p = p;
      }

      /** A part where it belongs, on its way there from {@code x, y, z} blocks off, or tumbling away from there. */
      void part(float order, float x, float y, float z, Runnable draw) {
         float q = due(k, order);
         seed++;
         if (q <= 0.01F || lost > 1) {
            return;
         }
         PoseStack at = m.pose();
         at.pushPose();
         if (lost > 0) {
            float s = Math.max(0.01F, 1 - lost * lost);
            at.translate(x * lost * 0.5F, y * lost * 0.4F, z * lost * 0.5F);
            at.mulPose(Axis.of(new Vector3f(Mth.sin(seed * 1.7F), 0.4F, Mth.cos(seed * 2.3F)).normalize()).rotation(lost * 2.2F));
            at.scale(s, s, s);
         } else if (q != 1) {
            float far = 1 - q, s = Math.min(1, 0.25F + 0.75F * q);
            at.translate(x * far, y * far, z * far);
            at.mulPose(Axis.of(new Vector3f(Mth.sin(seed * 1.7F), 0.4F, Mth.cos(seed * 2.3F)).normalize()).rotation(far * 2.6F));
            at.scale(s, s, s);
         }
         draw.run();
         at.popPose();
      }

      /** The lights come on when everything is in. */
      float lit(float order) {
         return lost > 0 ? Math.max(0, 0.6F - lost * 2) : Mth.clamp((due(k, order) - 0.9F) * 10, 0, 1) * (k < 1 ? 0.45F : 1);
      }
   }

   private static Vector3f mix(Vector3f a, Vector3f b, float k) {
      return new Vector3f(a).lerp(b, k);
   }

   private static Vector3f joint(Vector3f a, Vector3f tip, Vector3f pole, float one, float two) {
      Vector3f way = new Vector3f(tip).sub(a);
      float d = way.length(), most = one + two - 0.015F;
      if (d > most) {
         tip.set(way.mul(most / d)).add(a);
         d = most;
      }
      d = Math.max(d, Math.abs(one - two) + 0.05F);
      way = new Vector3f(tip).sub(a);
      if (way.lengthSquared() < 1.0E-6F) {
         way.set(0, 1, 0);
      }
      way.normalize();
      float along = (one * one - two * two + d * d) / (2 * d), off = (float)Math.sqrt(Math.max(0, one * one - along * along));
      Vector3f up = new Vector3f(pole).sub(new Vector3f(way).mul(pole.dot(way)));
      if (up.lengthSquared() < 1.0E-5F) {
         up.set(0, 0, -1);
      }
      up.normalize();
      return new Vector3f(a).add(way.mul(along)).add(up.mul(off));
   }

   /** {@code own}: seen by the wearer from inside, so only arms and legs. */
   static void draw(PoseStack pose, MultiBufferSource buffers, int light, Player p, HumanoidModel<?> body, float partial, float age, boolean own) {
      GoliathLook g = ALL.get(p.getId());
      if (g != null) {
         g.paint(pose, buffers, light, p, body, partial, age, own);
      }
   }

   private void paint(PoseStack pose, MultiBufferSource buffers, int light, Player p, HumanoidModel<?> body, float partial, float age, boolean own) {
      float k = Mth.lerp(partial, openOld, open), lost = fall < 0 ? 0 : (fall + partial) / 26;
      if (k <= 0) {
         return;
      }
      Mech.Paint paint = Mech.paint(p);
      boolean upright = Gfx.inLevel() && (p.getPose() == Pose.STANDING || p.getPose() == Pose.CROUCHING);
      Matrix4f in = upright ? new Matrix4f(pose.last().pose()).invert() : null;
      Vec3 cam = Minecraft.getInstance().gameRenderer.getMainCamera().getPosition();
      PoseStack back = new PoseStack();
      body.body.translateAndRotate(back);
      Matrix4f torso = back.last().pose();
      float stood = ease(Mth.lerp(partial, groundOld, ground)), up = ease(Mth.lerp(partial, heldOld, held));

      Vector3f[] hip = new Vector3f[2], knee = new Vector3f[2], ankle = new Vector3f[2], toe = new Vector3f[2], shoulder = new Vector3f[2], elbow = new Vector3f[2], fist = new Vector3f[2];
      for (int i = 0; i < 2; i++) {
         int side = i == 0 ? -1 : 1;
         hip[i] = torso.transformPosition(new Vector3f(side * 0.42F, 0.74F, 0.1F));
         Vector3f rest = new Vector3f(hip[i]).add(side * 0.1F, 1.36F, 0.1F + side * 0.12F);
         toe[i] = new Vector3f(0, 0, -1);
         float tread = 0;
         if (in != null && foot[i] != null) {
            float t = step[i] == 0 ? 1 : ease(1 - (step[i] - partial) / STEP);
            tread = Mth.sin(t * Mth.PI);
            Vec3 w = left[i].lerp(foot[i], t).add(0, tread * 0.3 + ANKLE, 0).subtract(cam);
            Vector3f at = in.transformPosition(w.toVector3f());
            if (at.lengthSquared() < 16) {
               rest = mix(rest, at, stood);
            }
         }
         ankle[i] = rest;
         toe[i].y = tread * 0.5F * (step[i] > STEP / 2 ? 1 : -0.3F) + (1 - stood) * 0.5F;
         knee[i] = joint(hip[i], ankle[i], new Vector3f(side * 0.22F, 0, -1), THIGH, SHIN);

         shoulder[i] = torso.transformPosition(new Vector3f(side * 0.76F, -0.02F, 0.06F));
         ModelPart arm = i == 0 ? body.rightArm : body.leftArm;
         PoseStack a = new PoseStack();
         arm.translateAndRotate(a);
         Vector3f way = a.last().pose().transformDirection(new Vector3f(0, 1, 0)).normalize();
         float hang = Math.max(0, way.y);
         Vector3f tip = new Vector3f(shoulder[i]).add(new Vector3f(way).mul(1.26F)).add(side * 0.2F * hang, 0, -0.24F * hang);
         tip.y += 0.03F * Mth.sin(age * 0.07F + i);
         if (up > 0) {
            tip = mix(tip, torso.transformPosition(new Vector3f(side * 0.5F, -1.2F, -0.12F)), up);
         }
         if (blow > 0 && this.arm == i) {
            float t = 1 - (blow - partial) / BLOW, reach = t < 0.25F ? -0.5F * ease(t / 0.25F) : t < 0.48F ? Mth.lerp(ease((t - 0.25F) / 0.23F), -0.5F, 1) : 1 - ease((t - 0.48F) / 0.52F);
            float look = Mth.sin(p.getViewXRot(partial) * Mth.DEG_TO_RAD);
            Vector3f to = reach < 0 ? new Vector3f(shoulder[i]).add(side * 0.2F, 0.45F, 0.75F) : new Vector3f(shoulder[i]).add(-side * 0.45F, 0.1F + look, -1.45F);
            tip = mix(tip, to, Math.abs(reach));
         }
         if (stomp > 0) {
            float t = 1 - (stomp - partial) / STOMP, fall = t < 0.3F ? ease(t / 0.3F) : 1 - ease((t - 0.6F) / 0.4F);
            tip = mix(tip, torso.transformPosition(new Vector3f(side * 0.38F, 1.5F, -0.62F)), fall);
         }
         if (toss > 0) {
            float t = 1 - (toss - partial) / THROW;
            tip = mix(tip, new Vector3f(shoulder[i]).add(-side * 0.24F, -0.25F, -1.4F), Mth.sin(t * Mth.PI));
         }
         fist[i] = tip;
         elbow[i] = joint(shoulder[i], tip, new Vector3f(side * 0.9F, 0.35F, 0.75F), UPPER, FORE);
      }
      float pulse = 0.78F + 0.22F * Mth.sin(age * 0.13F);
      for (int round = 0; round < 2; round++) {
         Pen n = new Pen(new Mech(pose, buffers, light, round == 1), k, lost, paint, p);
         for (int i = 0; i < 2; i++) {
            int side = i == 0 ? -1 : 1;
            leg(n, side, hip[i], knee[i], ankle[i], toe[i], pulse);
            arm(n, side, shoulder[i], elbow[i], fist[i], pulse, up);
         }
         if (!own) {
            pose.pushPose();
            body.body.translateAndRotate(pose);
            trunk(n, age, pulse);
            pose.popPose();
         }
      }
      if (load != null && up > 0.02F && lost == 0) {
         pose.pushPose();
         body.body.translateAndRotate(pose);
         pose.translate(0, Mth.lerp(up, -0.5F, -1.26F), -0.12F);
         pose.scale(-0.86F, -0.86F, 0.86F);
         pose.translate(-0.5F, 0, -0.5F);
         Minecraft.getInstance().getBlockRenderer().renderSingleBlock(load, pose, buffers, light, OverlayTexture.NO_OVERLAY);
         pose.popPose();
      }
   }

   private static void leg(Pen n, int side, Vector3f hip, Vector3f knee, Vector3f ankle, Vector3f toe, float pulse) {
      Mech m = n.m;
      Mech.Paint c = n.paint;
      Vector3f front = new Vector3f(knee).sub(new Vector3f(hip).add(ankle).mul(0.5F)).add(0, 0, -0.01F).normalize();
      float l = m.stand(hip, knee, front);
      n.part(THIGHS, side * 1.7F, 0, 0.4F, () -> {
         m.box(-2.68F, -2, -2.68F, 2.68F, 2, 2.68F, 1, Mech.DARK);
         m.box(-1.59F, 1, -1.59F, 1.59F, l - 1, 1.59F, 0.9F, Mech.STEEL);
         m.box(-2.93F, 1.6F, -0.73F, 2.93F, l * 0.8F, 3.29F, 0.78F, c.main());
         m.box(-0.98F, 2.4F, 2.93F, 0.98F, l * 0.7F, 3.78F, 0.8F, c.trim());
      });
      m.pop();
      float s = m.stand(knee, ankle, front);
      n.part(SHINS, side * 1.5F, 0.3F, -0.8F, () -> {
         m.box(-2.32F, -1.9F, -2.32F, 2.32F, 1.9F, 2.32F, 1, Mech.DARK);
         m.box(-1.83F, -1.6F, 1.95F, 1.83F, 2.2F, 3.78F, 0.7F, c.trim());
         m.box(-1.46F, 1, -1.46F, 1.46F, s, 1.46F, 1, Mech.STEEL);
         m.box(-2.81F, 2.6F, -2.07F, 2.81F, s - 0.6F, 3.05F, 1.12F, c.main());
         m.lamp(-2.99F, 4, -0.49F, 2.99F, s - 3, 0.49F, c.glow(), 0.75F * pulse * n.lit(SHINS));
      });
      m.pop();
      // two rams behind the knee
      if (Look.much() > 0.6F && n.lost == 0 && due(n.k, THIGHS) > 0.95F) {
         Vector3f behind = new Vector3f(front).mul(-0.13F);
         m.piston(mix(hip, knee, 0.35F).add(behind), mix(knee, ankle, 0.45F).add(behind), front, 6.5F, 0.6F);
      }
      Vector3f way = new Vector3f(toe).normalize();
      m.stand(ankle, new Vector3f(ankle).add(way), new Vector3f(0, -1, 0));
      // from here y runs to the toes and z is up
      n.part(FEET, side * 1.2F, 1.2F, 0, () -> {
         m.box(-2.68F, -2.4F, -1.71F, 2.68F, 2.2F, 1.71F, 1, Mech.DARK);
         m.box(-3.54F, -3.8F, -3.17F, 3.54F, 4.6F, -1.22F, 0.92F, Mech.STEEL);
         m.box(-3.17F, 0.6F, -1.71F, 3.17F, 6.2F, 1.1F, 0.68F, c.main());
         m.box(-2.93F, -4.4F, -2.93F, 2.93F, -2.2F, 0.73F, 1, c.trim());
         for (int t = -1; t <= 1; t += 2) {
            m.box(t * 1.6F - 0.9F, 4, -3.29F, t * 1.6F + 0.9F, 7, -1.46F, 0.7F, Mech.DARK);
         }
      });
      m.pop();
   }

   private static void arm(Pen n, int side, Vector3f shoulder, Vector3f elbow, Vector3f fist, float pulse, float open) {
      Mech m = n.m;
      Mech.Paint c = n.paint;
      Vector3f out = new Vector3f(side, 0, 0.35F);
      float l = m.stand(shoulder, elbow, out);
      n.part(UPPERS, side * 1.8F, -0.4F, 0.3F, () -> {
         m.box(-2.44F, -2, -2.44F, 2.44F, 2, 2.44F, 1, Mech.DARK);
         m.box(-1.46F, 1, -1.46F, 1.46F, l - 1, 1.46F, 1, Mech.STEEL);
         m.box(-2.32F, 2.4F, -1.22F, 2.32F, l * 0.82F, 2.56F, 0.85F, c.main());
      });
      m.pop();
      float f = m.stand(elbow, fist, out);
      n.part(FORES, side * 2.1F, 0.3F, -0.7F, () -> {
         m.box(-2.2F, -1.8F, -2.2F, 2.2F, 1.8F, 2.2F, 1, Mech.DARK);
         m.lamp(-0.98F, -0.8F, -2.38F, 0.98F, 0.8F, 2.38F, c.glow(), pulse * n.lit(FORES));
         m.box(-1.71F, 1, -1.71F, 1.71F, f, 1.71F, 1, Mech.STEEL);
         m.box(-3.05F, 1.8F, -2.32F, 3.05F, f - 1, 3.29F, 1.14F, c.main());
         m.box(-1.22F, 2.4F, 2.93F, 1.22F, f - 1.6F, 4.15F, 1, c.trim());
         m.lamp(-3.35F, 3.2F, -0.49F, 3.35F, f - 2.6F, 0.49F, c.glow(), 0.8F * pulse * n.lit(FORES));
      });
      // a two-jawed grab: shut for a blow, wide to lift
      n.part(FISTS, side * 1.4F, 1, -1.2F, () -> {
         m.box(-2.81F, f - 1, -2.81F, 2.81F, f + 0.9F, 2.81F, 1, Mech.DARK);
         for (int j = -1; j <= 1; j += 2) {
            m.pose().pushPose();
            m.pose().translate(0, (f + 0.6F) / 16, j * 1.5F / 16);
            m.pose().mulPose(Axis.XP.rotation(j * 0.75F * open));
            m.box(-2.44F, 0, -1.16F, 2.44F, 2.8F, 1.16F, 1, c.trim());
            m.pose().translate(0, 2.6F / 16, 0);
            m.pose().mulPose(Axis.XP.rotation(j * (-0.35F - 0.5F * open)));
            m.box(-2.07F, 0, -0.98F, 2.07F, 2.2F, 0.98F, 0.7F, Mech.STEEL);
            m.pose().popPose();
         }
      });
      m.pop();
      if (Look.much() > 0.6F && n.lost == 0 && due(n.k, FORES) > 0.95F) {
         Vector3f under = new Vector3f(shoulder).add(fist).mul(0.5F).sub(elbow).normalize().mul(0.12F);
         m.piston(mix(shoulder, elbow, 0.3F).add(under), mix(elbow, fist, 0.35F).add(under), out, 5, 0.55F);
      }
   }

   /** Hips, spine, yoke and cage; the pen stands in the wearer's chest. */
   private static void trunk(Pen n, float age, float pulse) {
      Mech m = n.m;
      Mech.Paint c = n.paint;
      n.part(HIPS, 0, 0.6F, 1.4F, () -> {
         m.box(-6.6F, 10.6F, 2, 6.6F, 13.4F, 4.6F, 1, Mech.DARK);
         for (int s = -1; s <= 1; s += 2) {
            m.box(s * 5.6F - 1.2F, 10, -2.6F, s * 5.6F + 1.2F, 13.6F, 4, 1, Mech.STEEL);
            m.box(s * 6.9F - 0.6F, 9.2F, -2, s * 6.9F + 0.6F, 14.6F, 3, 0.8F, c.main());
         }
      });
      n.part(SPINE, 0, -0.4F, 1.9F, () -> {
         m.box(-1.6F, -1, 3, 1.6F, 11, 5.2F, 1, Mech.STEEL);
         for (int i = 0; i < 4; i++) {
            m.box(-2.3F, 0.4F + i * 2.7F, 4.4F, 2.3F, 2.3F + i * 2.7F, 6, 0.9F, i % 2 == 0 ? Mech.DARK : c.trim());
         }
         for (int s = -1; s <= 1; s += 2) {
            m.box(s * 3.9F - 1.5F, 0.2F, 3.2F, s * 3.9F + 1.5F, 8.4F, 6.4F, 0.88F, c.main());
            // stacks that glow at the mouth
            m.box(s * 4 - 0.9F, -4.2F, 4.4F, s * 4 + 0.9F, 0.4F, 6.2F, 1.2F, Mech.DARK);
            m.lamp(s * 4 - 0.6F, -4.35F, 4.7F, s * 4 + 0.6F, -4.1F, 5.9F, 0xFFFF9A4A, (0.5F + 0.4F * Mth.sin(age * 0.3F + s)) * n.lit(LIVE));
         }
      });
      n.part(YOKE, 0, -1.7F, 0.5F, () -> {
         m.box(-10.5F, -1.7F, 2.2F, 10.5F, 1.1F, 4.6F, 1, Mech.DARK);
         for (int s = -1; s <= 1; s += 2) {
            m.box(s * 12.2F - 3.8F, -4, -4, s * 12.2F + 3.8F, 0.4F, 5, 1.1F, c.main());
            m.box(s * 12.4F - 2.9F, -5.4F, -3, s * 12.4F + 2.9F, -3.9F, 4, 1.25F, c.trim());
            m.box(s * 7.4F - 0.9F, -2, -3.4F, s * 7.4F + 0.9F, 0.4F, 3, 1, Mech.STEEL);
            m.lamp(s * 12.2F - 2.6F, -2.4F, -4.5F, s * 12.2F + 2.6F, -1.7F, -4, c.glow(), pulse * n.lit(YOKE));
         }
      });
      n.part(CAGE, 0, -0.5F, -1.9F, () -> {
         for (int s = -1; s <= 1; s += 2) {
            // two ribs come round from the yoke and leave the suit's own core in sight
            m.box(s * 5.4F - 0.9F, 0, -4.6F, s * 5.4F + 0.9F, 9.6F, -3.2F, 0.85F, c.main());
            m.box(s * 5.9F - 0.7F, 0.4F, -4, s * 5.9F + 0.7F, 1.8F, 3.2F, 1, Mech.STEEL);
            m.box(s * 5.9F - 0.7F, 8, -4, s * 5.9F + 0.7F, 9.4F, 3.2F, 1, Mech.STEEL);
            // roll bars beside the helmet
            m.box(s * 5.3F - 0.55F, -9, 2.6F, s * 5.3F + 0.55F, 0, 3.7F, 1, Mech.STEEL);
            m.box(s * 5.3F - 0.55F, -9.7F, -3.4F, s * 5.3F + 0.55F, -8.6F, 3.7F, 1, Mech.STEEL);
            m.lamp(s * 5.3F - 0.7F, -9.5F, -3.7F, s * 5.3F + 0.7F, -8.8F, -3.3F, 0xFFF4FAFF, n.lit(LIVE));
         }
         m.box(-5.4F, -9.8F, 2.6F, 5.4F, -8.6F, 3.7F, 1, c.trim());
         m.box(-5.6F, 9, -4.7F, 5.6F, 10.4F, -3.4F, 1, Mech.DARK);
      });
      // the frame's own reactor on its back: two rings turning against each other
      n.part(CAGE, 0, 0, 2.4F, () -> {
         m.pose().pushPose();
         m.pose().translate(0, 5.4F / 16, 6.4F / 16);
         m.box(-2.6F, -2.6F, -0.6F, 2.6F, 2.6F, 0.5F, 1, Mech.DARK);
         m.lamp(-1.1F, -1.1F, 0.3F, 1.1F, 1.1F, 1, c.glow(), pulse * n.lit(LIVE));
         for (int r = 0; r < 2; r++) {
            float wide = r == 0 ? 2 : 3;
            m.pose().pushPose();
            m.pose().mulPose(Axis.ZP.rotation(age * (r == 0 ? 0.12F : -0.07F)));
            for (int i = 0; i < 6; i++) {
               m.pose().pushPose();
               m.pose().mulPose(Axis.ZP.rotationDegrees(i * 60));
               m.box(-wide * 0.42F, wide - 0.4F, 0.2F, wide * 0.42F, wide + 0.3F, 1.1F - r * 0.3F, 1, i % 3 == 0 ? c.trim() : Mech.STEEL);
               m.pose().popPose();
            }
            m.pose().popPose();
         }
         m.pose().popPose();
      });
   }
}
