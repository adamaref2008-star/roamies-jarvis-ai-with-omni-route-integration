package dev.skyforge.ai.motion;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import com.mojang.math.Axis;
import dev.skyforge.ai.mixin.Shake;
import dev.skyforge.client.ClientState;
import dev.skyforge.client.Draw;
import dev.skyforge.client.gfx.Gfx;
import dev.skyforge.net.BeamPayload;
import dev.skyforge.suit.SuitHelper;
import dev.skyforge.weapon.MissileEntity;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.function.Consumer;
import net.minecraft.client.Minecraft;
import net.minecraft.client.player.LocalPlayer;
import net.minecraft.client.renderer.MultiBufferSource;
import net.minecraft.core.particles.ParticleTypes;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.phys.Vec3;
import net.neoforged.neoforge.client.event.RenderLevelStageEvent;

/** Bolts, muzzle flashes, hits, missile trails and explosions, out in the world. */
final class Shots {
   private static final int MOST = 160;

   private static final class Shot {
      final BeamPayload b;
      final int life;
      int age;
      /** Whose blaster it came out of, and where its muzzle was. */
      LivingEntity who;
      Vec3 mouth;

      Shot(BeamPayload b, int life) {
         this.b = b;
         this.life = life;
      }
   }

   private static final class Wave {
      Vec3 at, dir;
      int rgb, life, age;
      float from, to;
   }

   private static final class Blast {
      Vec3 at;
      int age, seed;
   }

   private static final class Trail {
      final ArrayDeque<Vec3> path = new ArrayDeque<>();
      MissileEntity m; // null once it has gone off
   }

   private static final List<Shot> SHOTS = new ArrayList<>();
   private static final List<Wave> WAVES = new ArrayList<>();
   private static final List<Blast> BLASTS = new ArrayList<>();
   private static final Map<Integer, Trail> TRAILS = new HashMap<>();
   private static boolean listening;

   private Shots() {
   }

   static void clear() {
      SHOTS.clear();
      WAVES.clear();
      BLASTS.clear();
      TRAILS.clear();
      Puffs.clear();
      Nanites.clear();
      Flames.clear();
      Wake.clear();
      Downwash.clear();
      Lamps.clear();
      Strike.clear();
   }

   static void ring(Vec3 at, Vec3 dir, int rgb, float from, float to, int life) {
      Wave w = new Wave();
      w.at = at;
      w.dir = dir;
      w.rgb = rgb;
      w.from = from;
      w.to = to;
      w.life = life;
      WAVES.add(w);
   }

   private static void fired(BeamPayload b) {
      if (Minecraft.getInstance().level == null) {
         return;
      }
      if (Nanites.ours(b)) {
         ClientState.BEAMS.removeIf(k -> k.data() == b);
         Nanites.begin(b);
         return;
      }
      if (Volley.ours(b)) {
         ClientState.BEAMS.removeIf(k -> k.data() == b);
         if (b.width() != dev.skyforge.ai.arms.Gun.BURST_OPEN) {
            Motion.shot(b);
         }
         if (dev.skyforge.ai.arms.Gun.of(b.width()) == dev.skyforge.ai.arms.Gun.BEAM) {
            SHOTS.removeIf(s -> s.b.width() == b.width() && s.b.from().distanceToSqr(b.from()) < 6);      // one line, always the latest
         }
         if (SHOTS.size() < MOST) {
            Shot s = new Shot(b, Volley.life(b));
            s.who = b.width() == dev.skyforge.ai.arms.Gun.BURST_OPEN ? null : Minecraft.getInstance().level.getNearestPlayer(b.from().x, b.from().y, b.from().z, 2.6, false);
            SHOTS.add(s);
         }
         Volley.landed(Minecraft.getInstance(), b);
         return;
      }
      Motion.shot(b);
      if (b.color() == dev.skyforge.ai.gear.Running.ROPE) {
         ClientState.BEAMS.removeIf(k -> k.data() == b); // one taut line, drawn from the hand
         return;
      }
      if (b.color() == dev.skyforge.ai.gear.Running.CHARGE || b.color() == dev.skyforge.ai.gear.Running.SUNBEAM) {
         ClientState.BEAMS.removeIf(k -> k.data() == b); // drawn from the chest by Meridian
         return;
      }
      if (b.width() == 0) { // a flamethrower: one jet per hand, refreshed while it burns
         SHOTS.removeIf(s -> s.b.width() == 0 && s.b.from().distanceToSqr(b.from()) < 6);
      }
      if (SHOTS.size() < MOST) {
         SHOTS.add(new Shot(b, b.width() == 0 ? 4 : steady(b) ? 2 : Charge.of(b.width()) >= 0 ? 9 : 7));
      }
      if (!steady(b) && b.width() > 0) {
         muzzle(b);
      }
      if (!steady(b) && b.width() > 0.04F && b.impact()) {
         Vec3 back = b.from().subtract(b.to()).normalize();
         ring(b.to(), back, b.color(), 0.1F, 0.7F + b.width() * 7, 8);
         int level = Charge.of(b.width());
         Strike.scar(Minecraft.getInstance(), b.to(), back.scale(-1), b.color(), level < 0 ? 0.5F : 0.8F + 0.35F * level);
         if (level >= 1) {
            Lamps.flash(b.to().add(back.scale(0.4)));
         }
         if (level >= 0) {                                 // white-hot bits thrown back off whatever it hit
            var dice = Minecraft.getInstance().level.random;
            for (int i = 0; i < 6 + level * 7; i++) {
               Vec3 out = new Vec3(dice.nextGaussian(), dice.nextGaussian() + 0.3, dice.nextGaussian()).normalize().add(back.scale(0.9)).scale(0.08 + dice.nextDouble() * (0.1 + level * 0.05));
               Puffs.spark(b.to().add(back.scale(0.1)), out, b.color());
            }
            if (level >= 2) {
               ring(b.to().add(back.scale(0.25)), back, 0xFFFFFF, 0.05F, 0.5F + level * 0.5F, 5);
               for (int i = 0; i < level * 2; i++) {
                  Puffs.add(b.to().add(back.scale(0.15)), back.scale(0.06), 0.05F, 0.12F, 0.5F, 18, 0.2F, 0.5F, 0.4F);
               }
            }
         }
      }
   }

   /** What a shot leaves behind at the hand: gas pushed out sideways in a ring, or from the rotary gun a spent case. */
   private static void muzzle(BeamPayload b) {
      var dice = Minecraft.getInstance().level.random;
      Vec3 dir = b.to().subtract(b.from()).normalize(), side = dir.cross(Math.abs(dir.y) > 0.9 ? new Vec3(1, 0, 0) : new Vec3(0, 1, 0)).normalize(), up = side.cross(dir);
      int level = Charge.of(b.width());
      if (level < 0) {
         Puffs.spark(b.from(), side.scale(0.16 + dice.nextDouble() * 0.06).add(0, 0.14, 0), 0xFFC060);
         if (dice.nextInt(3) == 0) {
            Puffs.add(b.from().add(dir.scale(0.15)), dir.scale(0.03).add(0, 0.02, 0), 0.02F, 0.03F, 0.16F, 12, 0, 0.7F, 0.25F);
         }
         return;
      }
      int n = 5 + level * 3;
      for (int i = 0; i < n; i++) {
         double a = i * Math.PI * 2 / n + dice.nextDouble() * 0.3;
         Vec3 out = side.scale(Math.cos(a)).add(up.scale(Math.sin(a)));
         Puffs.add(b.from().add(dir.scale(0.12)).add(out.scale(0.08)), out.scale(0.07 + 0.025 * level).add(dir.scale(0.05)), 0.004F, 0.03F, 0.14F + 0.05F * level, 9 + level * 3, 0, 0.9F, 0.22F);
         if (level > 0) {
            Puffs.spark(b.from().add(dir.scale(0.1)), out.scale(0.12).add(dir.scale(0.1 + dice.nextDouble() * 0.25)), b.color());
         }
      }
      if (level >= 2) {
         Lamps.flash(b.from());
      }
   }

   /** Beams that are sent every tick, as against single shots. */
   private static boolean steady(BeamPayload b) {
      return b.width() > 0.03F && b.width() < 0.04F || b.width() >= 0.29F;
   }

   static void tick(Minecraft mc) {
      if (!listening) {
         listening = true;
         Consumer<BeamPayload> before = ClientState.onBeam;
         ClientState.onBeam = b -> {
            if (before != null && b.width() > 0 && !Volley.ours(b) && !Nanites.ours(b) && b.color() != dev.skyforge.ai.gear.Running.ROPE && b.color() != dev.skyforge.ai.gear.Running.CHARGE) {
               before.accept(b);
            }
            fired(b);
         };
      }
      SHOTS.removeIf(s -> ++s.age > s.life);
      WAVES.removeIf(w -> ++w.age > w.life);
      BLASTS.removeIf(b -> ++b.age > 16);
      Puffs.tick();
      Nanites.tick(mc);
      Flames.tick();
      Wake.tick(mc);
      Downwash.tick(mc);
      Lamps.tick(mc);
      Strike.tick();
      for (Entity e : mc.level.entitiesForRendering()) {
         if (e instanceof MissileEntity m && !TRAILS.containsKey(m.getId())) {
            Trail t = new Trail();
            t.m = m;
            TRAILS.put(m.getId(), t);
            if (m.getOwner() instanceof LivingEntity owner && m.tickCount < 5) {
               Motion.launched(owner);
               for (int i = 0; i < 5; i++) {
                  Puffs.add(m.position(), Vec3.ZERO, 0.05F, 0.12F, 0.45F, 16, 0, 0.85F, 0.4F);
               }
            }
         }
      }
      for (Iterator<Trail> it = TRAILS.values().iterator(); it.hasNext();) {
         Trail t = it.next();
         if (t.m != null) {
            Vec3 dir = MissileRenderer.heading(t.m);
            if (t.m.isRemoved()) {
               blast(mc, t.m.position().add(dir.scale(0.5)));
               t.m = null;
            } else if (t.m.tickCount > MissileRenderer.COLD) {
               Vec3 at = t.m.position().add(0, 0.12, 0).add(MissileRenderer.weave(t.m, dir, t.m.tickCount)).subtract(dir.scale(0.6));
               t.path.addFirst(at);
               Vec3 step = t.m.getDeltaMovement();
               for (int i = 0; i < 3; i++) {
                  Puffs.add(at.subtract(step.scale(i / 3.0)), dir.scale(-0.06), 0.012F, 0.1F, 0.5F, 26, 0.2F, 0.55F, 0.5F);
               }
            }
         }
         if (t.path.size() > 26 || t.m == null && !t.path.isEmpty()) {
            t.path.removeLast();
         }
         if (t.m == null && t.path.isEmpty()) {
            it.remove();
         }
      }
   }

   private static void blast(Minecraft mc, Vec3 at) {
      LocalPlayer me = mc.player;
      double far = me.position().distanceTo(at);
      if (far > 128) {
         return;
      }
      Blast b = new Blast();
      b.at = at;
      b.seed = mc.level.random.nextInt(1000);
      BLASTS.add(b);
      Lamps.flash(at);
      var dice = mc.level.random;
      for (int i = 0; i < 24; i++) {                    // the ball itself: burning gas that turns to soot
         Vec3 out = new Vec3(dice.nextGaussian(), dice.nextGaussian() * 0.8 + 0.3, dice.nextGaussian()).normalize().scale(0.08 + dice.nextDouble() * 0.2);
         Puffs.add(at.add(out.scale(2)), out, 0.02F, 0.45F, 1.0F, 20, 0.6F, 0.05F, 0.95F);
      }
      for (int i = 0; i < 14; i++) {
         Puffs.spark(at, new Vec3(dice.nextGaussian(), dice.nextGaussian() + 0.5, dice.nextGaussian()).scale(0.3), 0xFFB040);
      }
      ring(at, new Vec3(0, 1, 0), 0xFFB060, 0.3F, 4.2F, 10);
      var r = mc.level.random;
      for (int i = 0; i < 16; i++) {
         Puffs.add(at, new Vec3(0, 0.05, 0), 0.17F, 0.45F, 1.3F, 34, 0.35F, 0.12F, 0.75F);
         if (i % 4 == 0) {
            mc.level.addParticle(ParticleTypes.LAVA, at.x, at.y, at.z, 0, 0, 0);
         }
      }
      if (far < 24) {
         Shake.ai$shake((float)(1 - far / 24) * 0.9F);
      }
   }

   // ── drawing ──

   static void render(RenderLevelStageEvent e) {
      if (e.getStage() == RenderLevelStageEvent.Stage.AFTER_SKY) {
         Flames.begin(e.getCamera().getPosition());
      }
      if (e.getStage() == RenderLevelStageEvent.Stage.AFTER_PARTICLES) {
         // after the water, which would wash over any fire in front of it
         var all = Minecraft.getInstance().renderBuffers().bufferSource();
         Wake.render(all, e.getCamera().getPosition(), e.getPartialTick().getGameTimeDeltaPartialTick(false));
         Puffs.render(all, e.getCamera().getPosition(), e.getPartialTick().getGameTimeDeltaPartialTick(false));
         Sonic.render(all, e.getCamera().getPosition(), e.getPartialTick().getGameTimeDeltaPartialTick(false));
         Flames.render(all);
      }
      // packs light the world between the two: anything see-through drawn before that is lost against the sky
      if (e.getStage() != (Gfx.shaderPack() ? RenderLevelStageEvent.Stage.AFTER_PARTICLES : RenderLevelStageEvent.Stage.AFTER_ENTITIES)) {
         return;
      }
      Minecraft mc = Minecraft.getInstance();
      if (mc.level == null || mc.player == null) {
         return;
      }
      float partial = e.getPartialTick().getGameTimeDeltaPartialTick(false), time = mc.player.tickCount + partial;
      Vec3 cam = e.getCamera().getPosition();
      MultiBufferSource.BufferSource buffers = mc.renderBuffers().bufferSource();
      PoseStack pose = new PoseStack();
      Nanites.render(buffers, cam, e.getFrustum(), partial);

      if (!TRAILS.isEmpty() || !BLASTS.isEmpty() || SHOTS.stream().anyMatch(s -> s.b.width() == 0)) {
         VertexConsumer fire = Gfx.fire(Flames.twice(buffers));
         for (Trail t : TRAILS.values()) {
            smoke(fire, pose, t, cam);
         }
         for (Shot s : SHOTS) {
            if (s.b.width() == 0) {
               torch(fire, pose, s, partial, time, cam);
            }
         }
         for (Blast b : BLASTS) {
            fireball(fire, pose, b, partial, cam);
         }
         buffers.endLastBatch();
      }


      VertexConsumer vc = Gfx.energy(Flames.twice(buffers));
      Ribbon.render(vc, pose, cam, partial, time);
      for (Shot s : SHOTS) {
         if (Volley.ours(s.b)) {
            if (s.who != null && (s.mouth == null || dev.skyforge.ai.arms.Gun.of(s.b.width()) == dev.skyforge.ai.arms.Gun.BEAM)) {
               Vec3 at = Arsenal.mouth(s.who, s.b);
               s.mouth = at == null ? s.mouth == null ? s.b.from() : s.mouth : at;
            }
            Volley.draw(vc, pose, s.mouth == null ? s.b : new BeamPayload(s.mouth, s.b.to(), s.b.color(), s.b.width(), s.b.impact()), s.age + partial, s.life, time, cam, e.getCamera().rotation());
         } else if (s.b.width() > 0) {
            bolt(vc, pose, s, partial, time, cam, e.getCamera().rotation());
         }
      }
      for (Entity k : mc.level.entitiesForRendering()) {
         if (k instanceof dev.skyforge.ai.arms.PlasmaBall ball) {
            Volley.Ball.draw(ball, partial, pose, vc, cam);
         }
      }
      Strike.render(vc, pose, partial, cam);
      Motion.lines(vc, pose, partial, cam);
      Seam.draw(vc, pose, partial, time, cam, e.getCamera().rotation());
      for (Wave w : WAVES) {
         float t = Math.min(1, (w.age + partial) / w.life), r = Mth.lerp(1 - (1 - t) * (1 - t), w.from, w.to);
         pose.pushPose();
         to(pose, w.at, cam);
         pose.mulPose(Shapes.along(w.dir));
         pose.mulPose(Axis.XP.rotationDegrees(90));
         Draw.ring(vc, pose, r * 0.82F, r, 32, 0, 1, w.rgb, (1 - t) * 0.55F);
         Draw.ring(vc, pose, r * 0.96F, r, 32, 0, 1, 0xFFFFFF, (1 - t) * 0.7F);
         pose.popPose();
      }
      for (Blast b : BLASTS) {
         float t = b.age + partial;
         if (t < 5) {
            pose.pushPose();
            to(pose, b.at, cam);
            Draw.orb(vc, pose, 1 + t * 0.6F, 0xFFF0C8, 1 - t / 5);
            pose.popPose();
         }
      }
      Scan.render(vc, pose, cam, partial, mc);
      own(vc, pose, mc, e, partial, time);
      Gfx.endEnergy(buffers);
      Flames.settle();
   }

   private static void to(PoseStack pose, Vec3 at, Vec3 cam) {
      pose.translate(at.x - cam.x, at.y - cam.y, at.z - cam.z);
   }

   private static void bolt(VertexConsumer vc, PoseStack pose, Shot s, float partial, float time, Vec3 cam, org.joml.Quaternionf face) {
      BeamPayload b = s.b;
      Vec3 from = b.from().subtract(cam), path = b.to().subtract(b.from()), dir = path.normalize();
      double length = path.length();
      float t = s.age + partial, w = b.width();
      if (steady(b)) {
         // a thread winding round the beam
         Vec3 side = dir.cross(Math.abs(dir.y) > 0.9 ? new Vec3(1, 0, 0) : new Vec3(0, 1, 0)).normalize(), up = dir.cross(side);
         int n = (int)Math.min(40, length * 2.5);
         float beat = 1 + 0.18F * Mth.sin(time * 2.1F);
         Draw.beam(vc, pose, from, from.add(path), w * 2.4F * beat, b.color(), 0.22F);
         Draw.beam(vc, pose, from, from.add(path), w * 0.9F * beat, b.color(), 0.6F);
         Draw.beam(vc, pose, from, from.add(path), w * 0.3F * beat, 0xFFFFFF, 0.95F);
         for (int i = 0; i < 6; i++) {               // rings run down it, the faster the further
            double d = length * Mth.frac(time * 0.09F + i / 6F);
            ringAt(vc, pose, from.add(dir.scale(d)), dir, (float)(w * (2.2 + Math.min(d, 8) * 0.12)), b.color(), 0.55F * (float)Math.min(1, d));
         }
         if (b.impact()) {                         // where it cuts: a white-hot point that spits
            var dice = new java.util.Random((long)time * 7919L + b.hashCode());
            for (int i = 0; i < 9; i++) {
               Vec3 out = side.scale(dice.nextGaussian()).add(up.scale(dice.nextGaussian())).subtract(dir.scale(0.3 + dice.nextDouble())).normalize().scale(0.15 + dice.nextDouble() * 0.5);
               Vec3 hit = from.add(dir.scale(length - 0.03));
               Draw.beam(vc, pose, hit.add(out.scale(0.25)), hit.add(out), 0.012F, i % 3 == 0 ? 0xFFFFFF : 0xFFC060, 0.9F);
            }
            flash(vc, pose, from.add(dir.scale(length - 0.05)), face, w * 7 * beat, time * 0.5F, b.color(), 0.8F);
         }
         for (int k = 0; k < 2; k++) {
         Vec3 last = null;
         for (int i = 0; i <= n; i++) {
            double d = length * i / n, a = d * 2.6 - time * 1.3 + k * Math.PI, r = w * 1.9;
            Vec3 at = from.add(dir.scale(d)).add(side.scale(Math.cos(a) * r)).add(up.scale(Math.sin(a) * r));
            if (last != null) {
               Draw.beam(vc, pose, last, at, w * 0.22F, b.color(), 0.35F);
            }
            last = at;
         }
         }
         flash(vc, pose, from, face, w * 5, time, b.color(), 0.35F);
         return;
      }
      if (Charge.of(w) >= 0) {
         blast(vc, pose, s, from, dir, length, t, time, face);
         return;
      }
      // the bolt itself, gone in three ticks, with rings left hanging where it passed
      float at = Math.min(1, t / 3);
      double head = length * at, tail = Math.max(0, head - 2.5 - w * 18);
      if (t < 3.6F) {
         Vec3 a = from.add(dir.scale(tail)), c = from.add(dir.scale(head));
         Strike.comet(vc, pose, a, c, 0.02F + w * 1.2F, b.color(), 1);
      }
      float fade = Math.max(0, 1 - t / s.life);
      if (w <= 0.04F) {                            // the rotary gun: three barrels' worth of fire, thrown wide, and a hot line that lingers
         if (t < 2) {
            for (int i = 0; i < 3; i++) {
               flash(vc, pose, from.add(dir.scale(0.06 + i * 0.1)), face, (0.2F - i * 0.05F) * (1 - t / 2), b.to().x * 9 + i * 2, i == 0 ? b.color() : 0xFFB040, 0.9F * (1 - t / 2));
            }
         }
         Draw.beam(vc, pose, from, from.add(path), w * 0.5F * fade, b.color(), 0.35F * fade);
      }
      if (w > 0.04F) {
         for (int i = 0; i < 4; i++) {
            double d = 0.9 + i * (1.1 + w * 5);
            if (d < head) {
               pose.pushPose();
               Vec3 p = from.add(dir.scale(d));
               pose.translate(p.x, p.y, p.z);
               pose.mulPose(Shapes.along(dir));
               pose.mulPose(Axis.XP.rotationDegrees(90));
               float r = (0.08F + w * 2.4F) * (1 + t * 0.32F) * (1 - i * 0.16F);
               Draw.ring(vc, pose, r * 0.8F, r, 22, time * 0.2F, 1, b.color(), fade * 0.75F);
               pose.popPose();
            }
         }
      }
      if (t < 3) {
         flash(vc, pose, from, face, 0.12F + w * 3.4F, b.from().x * 7, b.color(), 1 - t / 3);
      }
      if (b.impact() && t > 2) {
         flash(vc, pose, from.add(path), face, (0.2F + w * 5) * Math.min(1, (t - 2) / 2), b.to().z * 5, b.color(), fade);
      }
   }

   /**
    * The blaster's own shot. A white core the whole way that thins out at once, two ribbons wound round it that come loose and drift apart, and a
    * ring that rides on the front. From full power lightning jumps along it.
    */
   private static void blast(VertexConsumer vc, PoseStack pose, Shot s, Vec3 from, Vec3 dir, double length, float t, float time, org.joml.Quaternionf face) {
      BeamPayload b = s.b;
      int level = Charge.of(b.width()), rgb = b.color();
      float eye = from.lengthSqr() < 2.5 ? 0.3F : 1;       // out of your own palm: it must not hide what you aim at
      float w = 0.03F + 0.022F * level + (b.width() > 0.2F ? 0.04F : 0), all = s.life + 1, fade = Math.max(0, 1 - t / all), hot = Math.max(0, 1 - t / 4);
      double head = length * Math.min(1, (t + 0.35F) / 1.8F);
      Vec3 end = from.add(dir.scale(head)), side = dir.cross(Math.abs(dir.y) > 0.9 ? new Vec3(1, 0, 0) : new Vec3(0, 1, 0)).normalize(), up = dir.cross(side);
      if (hot > 0) {
         if (eye == 1) {
            Draw.beam(vc, pose, from, end, w * 2.6F * hot, rgb, 0.28F * hot);
         }
         Vec3 near = eye < 1 ? from.add(dir.scale(Math.min(head, 0.5))) : from;
         float slim = eye < 1 ? 0.6F : 1;
         Draw.beam(vc, pose, near, end, w * 1.2F * hot * slim, rgb, 0.7F * hot);
         Draw.beam(vc, pose, near, end, w * 0.55F * hot * slim, 0xFFFFFF, hot);
      }
      if (t < 2.6F) {
         Strike.comet(vc, pose, from.add(dir.scale(Math.max(eye < 1 ? Math.min(head - 0.1, 3.5) : 0, head - 3 - level))), end, 0.055F + 0.03F * level, rgb, 1);
         if (head > (eye < 1 ? 7 : 1.5)) {
            Strike.cone(vc, pose, end, dir, side, up, 0.34F + 0.14F * level, t * 1.1F, 4 + level, rgb, 0.9F);
         }
      }
      if (t > 1 && t < all) {                                // what is left of it breaks up and drifts on
         Strike.knots(vc, pose, from, dir, Math.min(length, 28), 1.1, t * 0.12F, w * 0.7F * fade, rgb, fade * 0.9F, eye < 1 ? 1.4 : 0.3);
      }
      if (t < 3.5F) {
         Strike.vents(vc, pose, from.add(dir.scale(0.12)), dir, side, up, (0.3F + 0.14F * level) * eye, t, rgb, (1 - t / 3.5F) * (0.4F + 0.6F * eye));
      }
      double wound = Math.min(head, 18);                    // further out they have come apart: a long miss must not turn into zigzags
      int n = (int)(wound * 3);
      for (int k = 0; k < (level == 0 ? 1 : 2); k++) {
         Vec3 last = null;
         for (int i = 0; i <= n; i++) {
            double d = wound * i / Math.max(1, n), a = d * (2.4 - 0.2 * level) - t * 0.9 + k * Math.PI, r = (w * 1.6 + t * (0.012 + 0.008 * level)) * Math.min(1, d * 1.5);
            Vec3 at = from.add(dir.scale(d)).add(side.scale(Math.cos(a) * r)).add(up.scale(Math.sin(a) * r));
            if (last != null) {
               Draw.beam(vc, pose, last, at, w * 0.3F * fade, k == 0 ? rgb : 0xFFFFFF, fade * fade * 0.75F * (float)Math.min(1, (18.5 - d) / 6));
            }
            last = at;
         }
      }
      if (level >= 2 && t < 6) {
         var dice = new java.util.Random((long)(b.to().x * 91) * 31 + (int)t);     // it jumps to a new path every tick
         for (int k = 0; k < level; k++) {
            double d = dice.nextDouble() * head * 0.6, step = Math.min(head * 0.08, 0.9);
            Vec3 last = from.add(dir.scale(d));
            for (int i = 0; i < 7 && d < head; i++) {
               d += step;
               double r = (0.1 + 0.1 * level) * Math.sin((i + 1) / 7.0 * Math.PI);
               Vec3 at = from.add(dir.scale(Math.min(d, head))).add(side.scale((dice.nextDouble() * 2 - 1) * r)).add(up.scale((dice.nextDouble() * 2 - 1) * r));
               Draw.beam(vc, pose, last, at, 0.012F + 0.004F * level, i % 2 == 0 ? 0xFFFFFF : rgb, fade * 0.9F);
               last = at;
            }
         }
      }
      for (int i = 0; i <= level; i++) {                  // one ring on the front for each step of power
         double d = head - 0.25 - i * (0.5 + 0.12 * level);
         if (d > 0.4 && t < 3.4F) {
            ringAt(vc, pose, from.add(dir.scale(d)), dir, (0.09F + w * 2.2F) * (1 + t * 0.2F) * (1 - i * 0.14F), rgb, 0.85F * (1 - t / 3.4F) * (d < 1.5 ? eye : 1));
         }
      }
      if (t < 5) {                                         // and one that opens in front of the palm and stays there
         float k = t / 5;
         ringAt(vc, pose, from.add(dir.scale(0.25 + k * 0.5)), dir, 0.08F + (0.2F + 0.16F * level) * eye * (1 - (1 - k) * (1 - k)), rgb, (1 - k) * eye);
      }
      if (t < 3) {
         flash(vc, pose, from, face, (0.14F + w * 2.4F + 0.03F * level) * eye, b.from().x * 7, rgb, (1 - t / 3) * (0.55F + 0.45F * eye));
      }
      if (b.impact() && t > 1.4F) {
         float k = Math.min(1, (t - 1.4F) / 1.6F);
         flash(vc, pose, from.add(dir.scale(length)), face, (0.25F + 0.16F * level) * k, b.to().z * 5 + time * 0.1F, rgb, fade);
         for (int i = 0; i < 5 + level * 2; i++) {       // spikes lying along the surface it hit
            double a = i * 2.4 + b.to().x, far = (0.35 + 0.22 * level) * k * (0.6 + 0.4 * Math.sin(i * 7.1));
            Vec3 at = from.add(dir.scale(length - 0.05)), out = side.scale(Math.cos(a)).add(up.scale(Math.sin(a))).subtract(dir.scale(0.45)).scale(far);
            Draw.beam(vc, pose, at.add(out.scale(0.35)), at.add(out), 0.014F, i % 2 == 0 ? 0xFFFFFF : rgb, fade * fade);
         }
      }
   }

   private static void ringAt(VertexConsumer vc, PoseStack pose, Vec3 at, Vec3 dir, float r, int rgb, float alpha) {
      pose.pushPose();
      pose.translate(at.x, at.y, at.z);
      pose.mulPose(Shapes.along(dir));
      pose.mulPose(Axis.XP.rotationDegrees(90));
      Draw.ring(vc, pose, r * 0.84F, r, 26, 0, 1, rgb, alpha * 0.7F);
      Draw.ring(vc, pose, r * 0.95F, r, 26, 0, 1, 0xFFFFFF, alpha);
      pose.popPose();
   }

   /** A star of light facing the viewer. */
   static void flash(VertexConsumer vc, PoseStack pose, Vec3 at, org.joml.Quaternionf face, float size, double turn, int rgb, float alpha) {
      pose.pushPose();
      pose.translate(at.x, at.y, at.z);
      pose.mulPose(face);
      pose.mulPose(Axis.ZP.rotation((float)(turn % 6.283)));
      for (int i = 0; i < 6; i++) {
         pose.mulPose(Axis.ZP.rotationDegrees(60));
         Draw.spike(vc, pose, size * 0.13F, size * (i % 2 == 0 ? 1.5F : 0.9F), i % 2 == 0 ? rgb : 0xFFFFFF, alpha);
      }
      Draw.orb(vc, pose, size * 0.55F, 0xFFFFFF, alpha * 0.8F);
      pose.popPose();
   }

   /** A flame in any colour: white-hot at the root, darker to the tip. 0 the body, 1 the outside, 2 the root. */
   private static int[] burn(int rgb, int which) {
      int hot = Strike.mix(rgb, 0xFFFFFF, 0.75F), deep = Strike.mix(rgb, 0, 0.5F);
      return which == 2 ? new int[]{0xFFFFFF, hot, rgb, rgb} : which == 1 ? new int[]{hot, rgb, rgb, deep} : new int[]{0xFFFFFF, Strike.mix(rgb, 0xFFFFFF, 0.35F), rgb, deep};
   }

   private static void torch(VertexConsumer fire, PoseStack pose, Shot s, float partial, float time, Vec3 cam) {
      int rgb = s.b.color();
      boolean plain = rgb == 0xFF8030;
      Vec3 path = s.b.to().subtract(s.b.from());
      float length = (float)Math.min(7, path.length()) * 1.05F, fade = Math.max(0, 1 - Math.max(0, s.age + partial - 1.5F) / 3);
      pose.pushPose();
      to(pose, s.b.from(), cam);
      pose.mulPose(Shapes.along(path.normalize()));
      for (int i = 0; i < 3; i++) {
         Draw.fire(fire, pose, 0.3F, length * (0.8F + 0.2F * Mth.sin(time * 1.3F + i * 2)), plain ? Draw.OUTER : burn(rgb, 1), 0.5F * fade, time * (1.2F + i * 0.2F), i * 2.1F, 1.1F);
      }
      Draw.fire(fire, pose, 0.2F, length * 0.75F, plain ? Draw.BODY : burn(rgb, 0), 0.8F * fade, time * 1.6F, 1, 0.8F);
      Draw.fire(fire, pose, 0.08F, length * 0.3F, plain ? Draw.BASE : burn(rgb, 2), fade, time * 2, 4, 0.2F);
      pose.popPose();
   }

   private static void smoke(VertexConsumer vc, PoseStack pose, Trail t, Vec3 cam) {
      Vec3 last = null;
      int i = 0;
      for (Vec3 p : t.path) {
         Vec3 at = p.subtract(cam).add(0, i * 0.012, 0);
         if (last != null && last.distanceToSqr(at) > 1.0E-4) {
            float k = i / 27F;
            int rgb = i < 3 ? 0xFF9A48 : i < 5 ? 0xB08870 : 0xA8A8AC;
            Draw.beam(vc, pose, last, at, 0.05F + k * 0.24F, rgb, (1 - k) * (i < 3 ? 0.6F : 0.24F));
         }
         last = at;
         i++;
      }
   }

   private static void fireball(VertexConsumer vc, PoseStack pose, Blast b, float partial, Vec3 cam) {
      float t = (b.age + partial) / 17F, fade = Math.max(0, 1 - t), grow = 1 - (1 - t) * (1 - t) * (1 - t);
      pose.pushPose();
      to(pose, b.at, cam);
      // tongues thrown out of the middle
      for (int i = 0; i < 9 && t < 0.7F; i++) {
         pose.pushPose();
         pose.mulPose(Axis.YP.rotationDegrees(i * 40 + b.seed));
         pose.mulPose(Axis.XP.rotationDegrees(25 + (i * 53 + b.seed) % 100));
         Draw.fire(vc, pose, 0.22F, 0.8F + grow * 2.1F, Draw.OUTER, 0.8F * (1 - t / 0.7F), b.age + partial + i, i, 1);
         pose.popPose();
      }
      pose.popPose();
   }

   /** The user's own cuts and shield wall, seen through their own eyes. */
   private static void own(VertexConsumer vc, PoseStack pose, Minecraft mc, RenderLevelStageEvent e, float partial, float time) {
      LocalPlayer p = mc.player;
      if (!mc.options.getCameraType().isFirstPerson() || !SuitHelper.powered(p)) {
         return;
      }
      float out = Edges.out(p, partial);
      if (out > 0) {
         pose.pushPose();
         pose.mulPose(e.getCamera().rotation());
         pose.scale(-1, -1, 1);
         Edges.own(vc, pose, out, p.getAttackAnim(partial), time);
         pose.popPose();
      }
      Motion m = Motion.of(p);
      if (m.swing == 0) {
         return;
      }
      pose.pushPose();
      pose.mulPose(e.getCamera().rotation());
      pose.scale(-1, -1, 1); // the same way up as a model
      if (m.swing > 0) {
         pose.pushPose();
         pose.translate(0, m.cut == 2 || m.cut == 9 ? 0.1F : 0.42F, 0);
         Shapes.cut(vc, pose, m.cut, m.cutAt(partial), Motion.color(p), 1.9F);
         pose.popPose();
      }
      pose.popPose();
   }
}
