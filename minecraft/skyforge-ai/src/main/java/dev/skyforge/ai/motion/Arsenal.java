package dev.skyforge.ai.motion;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.math.Axis;
import dev.skyforge.ai.arms.Gun;
import dev.skyforge.ai.arms.Guns;
import dev.skyforge.ai.gear.Stance;
import dev.skyforge.ai.view.Look;
import dev.skyforge.client.ClientState;
import dev.skyforge.client.Fx;
import dev.skyforge.net.PosePayload;
import dev.skyforge.registry.ModContent;
import dev.skyforge.suit.SuitHelper;
import java.util.HashMap;
import java.util.Map;
import net.minecraft.client.Minecraft;
import net.minecraft.sounds.SoundEvent;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.phys.Vec3;

/**
 * The machinery of one forearm blaster: what it is doing, and where each of its parts has got to. Every part follows the real trigger, charge, shots and heat; nothing is
 * played back from a recording, so firing again in the middle of anything simply carries on from there.
 */
public final class Arsenal {
   public enum State {
      STORED, DEPLOYING, IDLE, CHARGING, FULL, FIRING, COOLING, TRANSFORMING, INSPECTING, SHUT_DOWN, RETRACTING
   }

   static final int INSPECT = 64;
   private static final int REST = 130;
   private static final Map<Integer, Arsenal> ALL = new HashMap<>();

   Gun gun = Gun.PALM;
   State state = State.STORED;
   /** Now, and a tick ago: how far it is unfolded, filled, hot, its vents, and how far round its moving parts have gone. */
   float open, openOld, charge, chargeOld, heat, heatOld, vent, ventOld, spin, spinOld;
   /** Each barrel slides back by itself and comes home by itself. */
   final float[] back = new float[3], backOld = new float[3];
   private final float[] speed = new float[3];
   int inspect, barrel, sinceShot = 99;
   boolean hot, weak, fierce;
   float hurt;
   private int idle, looks = -1, full;
   private boolean slow;

   Arsenal() {
   }

   static Arsenal of(LivingEntity e) {
      return ALL.computeIfAbsent(e.getId(), k -> new Arsenal());
   }

   /** The muzzle as it is on the screen, so that shots leave the gun and not the palm. */
   private Vec3 mouth;
   private long mouthAt;

   private void seen(Vec3 at, boolean own) {
      Minecraft mc = Minecraft.getInstance();
      var cam = mc.gameRenderer.getMainCamera();
      if (own) {                                                              // your own hand has a lens of its own, and a shader pack puts it in another space
         var v = com.mojang.blaze3d.systems.RenderSystem.getModelViewMatrix().transformPosition(at.toVector3f());
         float lens = (float)(Math.tan(Math.toRadians(mc.options.fov().get() / 2.0)) / Math.tan(Math.toRadians(35)));
         at = new Vec3(new org.joml.Vector3f(v.x * lens, v.y * lens, v.z).rotate(cam.rotation()));
      }
      mouth = at.add(cam.getPosition());
      mouthAt = mc.level.getGameTime();
   }

   /** Null when nobody has drawn the gun just now, or drew it somewhere else than in the hand. */
   static Vec3 mouth(LivingEntity e) {
      Arsenal a = ALL.get(e.getId());
      long now = e.level().getGameTime();
      return a == null || a.mouth == null || now - a.mouthAt > 2 || now < a.mouthAt || a.mouth.distanceToSqr(e.getEyePosition()) > 9 ? null : a.mouth;
   }

   static void clear() {
      ALL.clear();
   }

   static void tick(Minecraft mc) {
      for (Player p : mc.level.players()) {
         of(p).player(mc, p);
      }
      if (mc.level.getGameTime() % 200 == 0) {
         ALL.keySet().removeIf(id -> mc.level.getEntity(id) == null);
      }
   }

   private void player(Minecraft mc, Player p) {
      PosePayload s = ClientState.POSES.get(p.getId());
      boolean on = s != null && SuitHelper.powered(p) && !p.isDeadOrDying();
      Gun want = on ? Guns.of(p) : Gun.PALM;
      boolean firing = on && s.firing() && want != Gun.PALM;
      int n = Guns.looks(p);
      if (looks >= 0 && n != looks && on && !s.flying() && !firing) {
         inspect = INSPECT;
         idle = 0;
         sound(p, ModContent.SERVO.get(), 0.5F, 1.1F * want.voice);
      }
      looks = n;
      if (firing || !on || s.flying()) {
         inspect = 0;
      }
      hot = on && s.has(PosePayload.HOT);
      weak = on && s.has(PosePayload.LOW);
      fierce = on && Stance.shape(p) == Stance.Shape.OVERDRIVE;
      hurt = on && want != Gun.PALM ? Mth.clamp((0.4F - Fx.integrity(p)) / 0.4F, 0, 1) : 0;
      State before = state;
      float was = charge;
      step(want, firing, on ? s.charge() / 30F : 0, on && (firing || idle < REST));
      if (gun == Gun.PALM) {
         return;
      }
      if (state != before) {
         switch (state) {
            case DEPLOYING -> sound(p, ModContent.SERVO.get(), 0.5F, 1.2F * gun.voice);
            case RETRACTING, TRANSFORMING -> sound(p, ModContent.SERVO.get(), 0.4F, 0.85F * gun.voice);
            case COOLING -> sound(p, SoundEvents.FIRE_EXTINGUISH, 0.22F, 1.5F);
            case SHUT_DOWN -> sound(p, ModContent.SHUTDOWN.get(), 0.5F, 1.4F);
            default -> {
            }
         }
      }
      if (firing && !gun.steady()) {                                       // a click for each stage, a clear note at the top
         for (float mark : new float[]{0.34F, 0.67F}) {
            if (was < mark && charge >= mark) {
               sound(p, SoundEvents.LEVER_CLICK, 0.25F, 1.5F * gun.voice);
            }
         }
         if (full == 1) {
            sound(p, ModContent.LOCK.get(), 0.4F, 0.8F + 0.5F * gun.voice);
         }
      }
      boolean own = p == mc.player && mc.options.getCameraType().isFirstPerson();
      if (vent > 0.5F && heat > 0.15F && p.tickCount % (own ? 4 : 2) == 0 && p.getRandom().nextFloat() < Look.much()) {
         Vec3 side = Vec3.directionFromRotation(0, p.getYRot() + 90).scale(SuitHelper.leftHanded(p) ? -1 : 1);
         Vec3 at = p.getEyePosition().add(side.scale(0.4)).add(0, own ? -0.5 : -0.35, 0).add(p.getViewVector(1).scale(own ? 0.5 : 0.35));
         Puffs.add(at, side.scale(0.04).add(0, 0.045, 0), 0.01F, 0.03F, 0.17F, 13, 0, 0.9F, 0.3F + 0.2F * heat);
      }
      if (hurt > 0.3F && p.getRandom().nextFloat() < 0.03F * hurt * Look.much()) {
         Vec3 at = p.getEyePosition().add(Vec3.directionFromRotation(0, p.getYRot() + (SuitHelper.leftHanded(p) ? -70 : 70)).scale(0.5)).add(0, -0.5, 0);
         for (int i = 0; i < 4; i++) {
            Puffs.spark(at, new Vec3(p.getRandom().nextGaussian(), p.getRandom().nextGaussian() + 1, p.getRandom().nextGaussian()).scale(0.05), 0xFFD080);
         }
      }
   }

   /** One tick. The menu's own copy of a blaster goes through here too. */
   void step(Gun want, boolean firing, float held, boolean wanted) {
      openOld = open;
      chargeOld = charge;
      heatOld = heat;
      ventOld = vent;
      spinOld = spin;
      if (gun != want) {                                                   // fold this one away first, then the next comes out of it
         wanted = false;
         slow = true;
         if (open < 0.03F || gun == Gun.PALM) {
            gun = want;
            open = openOld = 0;
            heat *= 0.3F;
            idle = 0;
            wanted = want != Gun.PALM;
         }
      }
      boolean swapping = gun != want;
      sinceShot++;
      idle = firing || sinceShot < 3 || inspect > 0 ? 0 : idle + 1;
      if (inspect > 0) {
         inspect--;
         wanted = true;
      }
      float rate = firing ? 0.22F : swapping ? 0.14F : slow ? Look.QUALITY.get() == Look.Quality.CINEMATIC ? 0.03F : 0.05F : 0.075F;
      open = Mth.clamp(open + (wanted ? rate : -rate), 0, 1);
      if (open >= 1) {
         slow = false;
      }
      float fill = !firing || hot ? 0 : gun == Gun.RAPID ? 0.55F : gun == Gun.BEAM ? 1 : Math.min(1, held);
      charge += (fill - charge) * (firing ? 0.45F : 0.3F);
      if (firing && fill >= 1 && charge > 0.9F) {
         charge = 1;
      }
      full = charge >= 1 ? full + 1 : 0;
      heat = hot ? Math.min(1, heat + 0.2F) : Math.max(0, heat * 0.985F - 0.0015F);
      boolean breathe = hot || !firing && sinceShot > 7 && heat > 0.22F || vent > 0.4F && !firing && heat > 0.1F;
      vent += ((breathe ? 1 : 0) - vent) * 0.22F;
      float pace = 0.03F + charge * charge * 0.55F + Math.max(0, 0.4F - sinceShot * 0.02F) * (gun == Gun.PARTICLE || gun == Gun.RAPID ? 1 : 0.3F) + (fierce ? 0.12F : 0);
      spin += pace * open;
      for (int i = 0; i < 3; i++) {
         backOld[i] = back[i];
         speed[i] = (speed[i] - back[i] * (gun == Gun.PLASMA || gun == Gun.PARTICLE ? 0.2F : 0.5F)) * 0.58F;
         back[i] += speed[i];
      }
      state = swapping ? State.TRANSFORMING : gun == Gun.PALM || open <= 0 ? State.STORED : hot ? State.SHUT_DOWN : inspect > 0 ? State.INSPECTING
         : sinceShot < 4 ? State.FIRING : firing ? charge >= 1 ? State.FULL : State.CHARGING : !wanted ? State.RETRACTING : open < 1 ? State.DEPLOYING : vent > 0.3F ? State.COOLING : State.IDLE;
   }

   /** A shot has just left it. */
   void fired(Gun g, int level) {
      if (g != gun) {
         return;
      }
      float[] kick = {0, 1.5F, 3.6F, 1.5F, 3.2F, 1.9F, 0.12F};
      boolean turns = g == Gun.RAPID || g == Gun.BURST;
      int which = turns ? barrel % (g == Gun.RAPID ? 2 : 3) : 0;
      barrel++;
      back[which] = Math.max(back[which], kick[g.ordinal()] * (0.7F + 0.1F * level));
      speed[which] = 0;
      heat = Math.min(1, heat + new float[]{0, 0.16F, 0.5F, 0.055F, 0.5F, 0.13F, 0.016F}[g.ordinal()]);
      sinceShot = 0;
      idle = 0;
      open = Math.max(open, 0.8F);
      if (!g.steady()) {
         charge *= 0.3F;
      }
   }

   private static void sound(Player p, SoundEvent s, float loud, float pitch) {
      Motion.sound(p, s, loud, pitch);
   }

   static float looking(LivingEntity e, float partial) {
      Arsenal a = ALL.get(e.getId());
      if (a == null || a.inspect == 0) {
         return 0;
      }
      float t = (INSPECT - a.inspect + partial) / INSPECT;
      return Mth.clamp(Math.min(t * 6, (1 - t) * 6), 0, 1);
   }

   // ── drawing ──

   /** Where everything is at this moment, for the shapes below. */
   record Now(float open, float charge, float heat, float vent, float spin, float[] back, float show, float flick, boolean fine, int glow, Mech.Paint paint, float bent) {
      float s(float a, float b) {
         float t = Mth.clamp((open - a) / (b - a), 0, 1);
         return t * t * (3 - 2 * t);
      }

      /** Light in the channels: a slow breath at rest, filling as it charges. */
      float lit(float more) {
         return flick * Mth.clamp(0.35F + 0.65F * charge + more, 0, 1.25F) * s(0.35F, 0.6F);
      }
   }

   Now now(Mech.Paint paint, float partial, float time) {
      float h = Mth.lerp(partial, heatOld, heat), flick = 1, i = inspect == 0 ? 0 : (INSPECT - inspect + partial) / INSPECT;
      if (hot) {
         flick = Mth.sin(time * 0.35F) > 0.2F ? 0.5F : 0.08F;              // shut down: one slow warning blink
      } else if (weak || hurt > 0.2F) {
         flick = Mth.frac(Mth.sin(Mth.floor(time * 0.7F) * 12.9898F) * 43758.547F) < 0.25F ? 0.2F : 0.85F;
      } else if (fierce) {
         flick = 1.05F + 0.2F * Mth.sin(time * 1.7F);
      } else {
         flick = 0.92F + 0.08F * Mth.sin(time * 0.12F);
      }
      float show = i == 0 ? 0 : Mth.clamp(Math.min((i - 0.14F) * 7, (0.84F - i) * 7), 0, 1);
      float[] b = new float[3];
      for (int k = 0; k < 3; k++) {
         b[k] = Mth.lerp(partial, backOld[k], back[k]);
      }
      int glow = 0xFF000000 | Jets.mix(paint.glow() & 0xFFFFFF, hot ? 0xFF3010 : 0xFF7A20, hot ? 0.9F : h * 0.75F);
      return new Now(Mth.lerp(partial, openOld, open), Mth.lerp(partial, chargeOld, charge), h, Math.max(Mth.lerp(partial, ventOld, vent), show), Mth.lerp(partial, spinOld, spin), b,
         show * show * (3 - 2 * show), flick, Look.QUALITY.get() != Look.Quality.LOW, glow, paint, hurt > 0.3F ? 0.05F * hurt : 0);
   }

   /** The whole thing, on top of a forearm that points along y. */
   void draw(Mech m, PoseStack pose, Mech.Paint paint, float partial, float time, int side) {
      if (gun == Gun.PALM) {
         return;
      }
      Now n = now(paint, partial, time);
      float shake = n.charge > 0.5F ? (n.charge - 0.5F) * 0.14F : 0;
      pose.pushPose();
      pose.mulPose(Axis.YP.rotationDegrees(side * 48));                       // on the outer edge, where it can be seen from everywhere
      pose.translate(Mth.sin(time * 2.9F) * shake / 16, 0, (-2.9F + Mth.cos(time * 3.7F) * shake) / 16);
      float size = side == 0 ? 1 : 1.16F;
      pose.scale(size, size, size);
      pose.mulPose(Axis.ZP.rotation(n.bent));
      float turn = n.show * Mth.sin(Mth.clamp(n.show, 0, 1) * Mth.HALF_PI);
      Guts g = new Guts(m, pose, n, time);
      g.cradle(gun);
      pose.translate(0, 0, -turn * 0.06F);
      switch (gun) {
         case PRECISION -> g.precision();
         case PLASMA -> g.plasma();
         case RAPID -> g.rapid();
         case PARTICLE -> g.particle();
         case BURST -> g.burst();
         case BEAM -> g.beam();
         default -> {
         }
      }
      if (m.lamps && g.mouth != null && (side == 0 || dev.skyforge.client.gfx.Gfx.inLevel()) && !dev.skyforge.client.gfx.Gfx.mirroring && !Flames.shadow()) {
         seen(new Vec3(g.mouth), side == 0);
      }
      pose.popPose();
   }
}
