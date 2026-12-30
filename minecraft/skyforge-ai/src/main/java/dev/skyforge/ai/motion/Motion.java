package dev.skyforge.ai.motion;

import dev.skyforge.ai.mixin.Shake;
import dev.skyforge.client.ClientState;
import dev.skyforge.net.BeamPayload;
import dev.skyforge.net.PosePayload;
import dev.skyforge.suit.NanoForm;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.SuitHelper;
import java.util.HashMap;
import java.util.Map;
import net.minecraft.client.Minecraft;
import net.minecraft.client.model.PlayerModel;
import net.minecraft.client.model.geom.ModelPart;
import net.minecraft.core.particles.BlockParticleOption;
import net.minecraft.core.particles.ParticleTypes;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.sounds.SoundSource;
import net.minecraft.tags.ItemTags;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.phys.Vec3;

/** What each suited player's arms are up to: swings, blocks, recoil and launches. */
public final class Motion {
   static final int SWING = 11, GROW = 16, ROCKET = 14, TOUCH = 24;
   private static final Map<Integer, Motion> ALL = new HashMap<>();

   public final Flight flight = new Flight();
   /** Which cut of the three this is, and how many ticks of it are left. */
   int cut = 2, swing, grow, rocket, touch, ripple;
   float raise, raiseOld, kick, kickOld, aim, aimOld;
   NanoForm form = NanoForm.NONE;
   private int lastSwing, lastHurt;
   private boolean swung;
   private double lastPace;

   public static Motion of(LivingEntity e) {
      return ALL.computeIfAbsent(e.getId(), k -> new Motion());
   }

   public static void clear() {
      ALL.clear();
      Crash.clear();
      Shots.clear();
      Scan.clear();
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
      PosePayload pose = ClientState.POSES.get(p.getId());
      raiseOld = raise;
      kickOld = kick;
      aimOld = aim;
      kick *= 0.68F;
      swing = Math.max(0, swing - 1);
      grow = Math.max(0, grow - 1);
      rocket = Math.max(0, rocket - 1);
      touch = Math.max(0, touch - 1);
      ripple = Math.max(0, ripple - 1);
      Crash.jets(p, flight);
      boolean powered = SuitHelper.powered(p);
      NanoForm now = pose == null || !powered ? NanoForm.NONE : NanoForm.values()[pose.form()];
      if (now != form) {
         form = now;
         grow = now == NanoForm.NONE ? 0 : GROW;
      }
      boolean firing = pose != null && pose.firing();
      aim += ((firing ? 1 : 0) - aim) * 0.5F;
      boolean hurt = p.hurtTime > lastHurt;
      lastHurt = p.hurtTime;
      if (form == NanoForm.SHIELD && hurt) {
         ripple = 10;
         raise = Math.max(raise, 0.9F);
         kick = 0.7F;
      }
      raise += ((form != NanoForm.SHIELD ? 0 : firing || ripple > 0 ? 1 : 0.35F) - raise) * 0.4F;

      boolean fresh = p.swinging && (!swung || p.swingTime < lastSwing);
      swung = p.swinging;
      lastSwing = p.swingTime;
      if (fresh && powered && cuts(p)) {
         cut = form == NanoForm.MAUL ? 2 : swing > 0 || cut < 2 ? (cut + 1) % 3 : 0;
         swing = SWING;
         sound(p, SoundEvents.PLAYER_ATTACK_SWEEP, 0.55F, form == NanoForm.MAUL ? 0.55F : 1.1F + cut * 0.12F);
      }
      if (swing == SWING - 6 && form == NanoForm.MAUL) {
         slam(mc, p);
      }

      // other people's crashes: a sudden stop with something solid right there
      Vec3 moved = p.position().subtract(p.xo, p.yo, p.zo);
      double pace = moved.length();
      if (p != mc.player && pose != null && pose.flying() && !flight.crashing() && lastPace - pace > 0.9
         && !mc.level.noCollision(p, p.getBoundingBox().inflate(0.35))) {
         Crash.show(p, p.getLookAngle(), (float)Math.min(1, 0.2 + (lastPace - pace - 0.9) / 2.2), 24);
      }
      lastPace = pace;
   }

   /** Is there an edge in this hand? The suit's own blade and maul, or a sword or axe. */
   private boolean cuts(Player p) {
      ItemStack held = p.getMainHandItem();
      return held.isEmpty() ? form == NanoForm.BLADE || form == NanoForm.MAUL : held.is(ItemTags.SWORDS) || held.is(ItemTags.AXES);
   }

   private static void slam(Minecraft mc, Player p) {
      Vec3 at = p.position().add(Vec3.directionFromRotation(0, p.yBodyRot).scale(1.5));
      if (mc.level.noCollision(p, p.getBoundingBox().move(0, -0.6, 0))) {
         return; // nothing underneath to hit
      }
      Shots.ring(at.add(0, 0.08, 0), new Vec3(0, 1, 0), color(p), 0.3F, 3.4F, 10);
      var under = mc.level.getBlockState(net.minecraft.core.BlockPos.containing(at.x, p.getY() - 0.4, at.z));
      for (int i = 0; i < 28; i++) {
         double a = i / 28.0 * Math.PI * 2;
         if (!under.isAir()) {
            mc.level.addParticle(new BlockParticleOption(ParticleTypes.BLOCK, under), at.x + Math.cos(a), at.y + 0.15, at.z + Math.sin(a), Math.cos(a) * 0.3, 0.32, Math.sin(a) * 0.3);
         }
         mc.level.addParticle(ParticleTypes.DUST_PLUME, at.x, at.y + 0.1, at.z, Math.cos(a) * 0.3, 0.02, Math.sin(a) * 0.3);
      }
      sound(p, SoundEvents.MACE_SMASH_GROUND, 0.8F, 0.8F);
      if (p == mc.player) {
         Shake.ai$shake(0.7F);
      }
   }

   static int color(LivingEntity e) {
      Suit s = SuitHelper.active(e);
      return s == null ? 0x70E8FF : dev.skyforge.client.SuitRender.glowColor(s);
   }

   /** A shot left from near this player's hand. */
   static void shot(BeamPayload b) {
      Minecraft mc = Minecraft.getInstance();
      Player who = null;
      double best = 6.5;
      for (Player p : mc.level.players()) {
         double d = p.getEyePosition().distanceToSqr(b.from());
         if (d < best) {
            best = d;
            who = p;
         }
      }
      if (who != null) {
         Motion m = of(who);
         float w = b.width();
         float k = w == 0 ? 0.1F : w <= 0.021F ? 0.42F : w <= 0.036F ? 0.12F : w >= 0.29F ? 0.3F : w > 0.2F ? 1.7F : 0.65F + w * 5;
         m.kick = Math.max(m.kick, k);
      }
   }

   static void launched(LivingEntity e) {
      Motion m = of(e);
      m.rocket = ROCKET;
      m.kick = Math.max(m.kick, 0.8F);
   }

   static void sound(Player p, net.minecraft.sounds.SoundEvent s, float volume, float pitch) {
      p.level().playLocalSound(p.getX(), p.getY(), p.getZ(), s, SoundSource.PLAYERS, volume, pitch, false);
   }

   // ── how far along things are, 0 to 1 ──
   float cutAt(float partial) {
      return swing == 0 ? 0 : Mth.clamp((SWING - swing + partial) / SWING, 0, 1);
   }

   /** The blade's own journey: back a little, across fast, then hold. */
   static float strike(float t) {
      if (t < 0.24F) {
         return -0.14F * Mth.sin(t / 0.24F * Mth.HALF_PI);
      }
      float k = Mth.clamp((t - 0.24F) / 0.3F, 0, 1);
      return -0.14F + 1.14F * (1 - (1 - k) * (1 - k) * (1 - k));
   }

   /** How much of the swing's pose to use: all of it, easing out at the end. */
   static float hold(float t) {
      return t <= 0 ? 0 : Math.min(1, t * 9) * Mth.clamp((1 - t) / 0.3F, 0, 1);
   }

   float bell(int left, int all, float partial) {
      return left == 0 ? 0 : Mth.sin(Mth.clamp((all - left + partial) / all, 0, 1) * Mth.PI);
   }

   private static void set(ModelPart p, float k, float x, float y, float z) {
      p.xRot = Mth.lerp(k, p.xRot, x);
      p.yRot = Mth.lerp(k, p.yRot, y);
      p.zRot = Mth.lerp(k, p.zRot, z);
   }

   /** Turns the chest and carries the shoulders round with it. */
   private static void twist(PlayerModel<?> m, float y) {
      m.body.yRot = y;
      m.rightArm.z = Mth.sin(y) * 5;
      m.rightArm.x = -Mth.cos(y) * 5;
      m.leftArm.z = -Mth.sin(y) * 5;
      m.leftArm.x = Mth.cos(y) * 5;
   }

   public void apply(PlayerModel<?> m, LivingEntity e, float partial) {
      PosePayload pose = ClientState.POSES.get(e.getId());
      if (pose == null || !SuitHelper.powered(e) || flight.crashing()) {
         return;
      }
      boolean still = !pose.flying(), left = SuitHelper.leftHanded(e);
      ModelPart gun = left ? m.leftArm : m.rightArm, other = left ? m.rightArm : m.leftArm;
      int s = left ? -1 : 1;
      float time = e.tickCount + partial, k = Mth.lerp(partial, kickOld, kick), up = Mth.lerp(partial, raiseOld, raise), a = Mth.lerp(partial, aimOld, aim);

      if (still && swing == 0 && aim < 0.1F) {
         if (form == NanoForm.BLADE) {
            set(m.rightArm, 0.55F, -0.5F, 0.1F, 0.16F);
         } else if (form == NanoForm.MAUL) {
            set(m.rightArm, 0.6F, -0.35F, -0.2F, 0.1F);
            set(m.leftArm, 0.45F, -0.7F, 0.55F, 0);
         }
      }
      // the new shape growing out of the arm: hold it up and turn it over
      float g = bell(grow, GROW, partial);
      if (g > 0) {
         if (form == NanoForm.SHIELD) {
            set(m.leftArm, g, -1.5F, 0.3F, -0.3F);
         } else if (form == NanoForm.PODS) {
            m.body.xRot += g * 0.2F;
            set(m.rightArm, g, 0.35F, 0, 0.55F);
            set(m.leftArm, g, 0.35F, 0, -0.55F);
         } else {
            set(m.rightArm, g, -1.55F, -0.35F + (1 - g) * 1.2F, 0.35F);
         }
         m.head.xRot = Mth.lerp(g, m.head.xRot, 0.3F);
      }

      // aiming: the off hand steadies a cannon, or balances
      if (a > 0.05F && form != NanoForm.SHIELD) {
         set(other, a * 0.85F, form == NanoForm.CANNON ? -1.35F + m.head.xRot : 0.35F, form == NanoForm.CANNON ? s * 0.6F : 0, form == NanoForm.CANNON ? 0 : s * -0.4F);
         float hum = pose.charge() / 30F * 0.035F;
         gun.xRot += Mth.sin(time * 2.7F) * hum;
         gun.yRot += Mth.cos(time * 3.1F) * hum;
         if (still) {
            twist(m, s * 0.22F * a);
         }
      }
      if (k > 0.02F && form != NanoForm.SHIELD) {
         float snap = Math.min(1.6F, k);
         if (a > 0.05F || form != NanoForm.PODS) {
            gun.xRot -= snap * 0.62F;
            gun.z += snap * 2.2F;
         }
         m.head.xRot -= snap * 0.09F;
         m.body.xRot -= still ? snap * 0.07F : 0;
      }

      if (up > 0.02F && !left) {
         float brace = Mth.clamp((up - 0.35F) / 0.65F, 0, 1);
         set(m.leftArm, Math.min(1, up * 1.4F), Mth.lerp(brace, -0.75F, -1.42F + k * 0.3F), Mth.lerp(brace, 0.35F, 0.62F), 0.1F);
         set(m.rightArm, brace * 0.9F, -1.05F, -0.75F, 0);
         if (still) {
            set(m.rightLeg, brace * 0.7F, 0.42F, 0, 0.08F);
            set(m.leftLeg, brace * 0.7F, -0.38F, 0, -0.08F);
         }
      }

      float r = bell(rocket, ROCKET, partial);
      if (r > 0) {
         m.body.xRot += still ? r * 0.28F : 0;
         set(m.rightArm, r, 0.55F, 0, 0.62F);
         set(m.leftArm, r, 0.55F, 0, -0.62F);
         m.head.xRot -= r * 0.12F;
         if (still) {
            set(m.rightLeg, r * 0.7F, 0.38F, 0, 0.1F);
            set(m.leftLeg, r * 0.7F, -0.32F, 0, -0.1F);
         }
      }

      float t = cutAt(partial), h = hold(t), c = strike(t);
      if (h > 0) {
         switch (cut) {
            case 0 -> { // flat, right to left
               set(m.rightArm, h, -1.42F, Mth.lerp(c, 1.15F, -1.05F), 0.1F);
               set(m.leftArm, h * 0.7F, 0.4F, 0, -0.5F);
               twist(m, Mth.lerp(c, 0.55F, -0.5F) * h);
            }
            case 1 -> { // low on the left, up and out to the right
               set(m.rightArm, h, Mth.lerp(c, -0.65F, -2.25F), Mth.lerp(c, -1F, 0.85F), 0);
               set(m.leftArm, h * 0.7F, -0.4F, 0.2F, -0.35F);
               twist(m, Mth.lerp(c, -0.5F, 0.5F) * h);
            }
            default -> { // over the top, both hands if it is the maul
               float x = Mth.lerp(c, -3.05F, -0.45F);
               set(m.rightArm, h, x, -0.12F, 0);
               set(m.leftArm, h * (form == NanoForm.MAUL ? 1 : 0.5F), form == NanoForm.MAUL ? x : -0.6F, form == NanoForm.MAUL ? 0.45F : 0, 0);
               if (still) {
                  m.body.xRot += Mth.lerp(c, -0.15F, 0.42F) * h;
                  set(m.leftLeg, h * 0.7F, -0.5F, 0, 0);
                  set(m.rightLeg, h * 0.7F, 0.45F, 0, 0);
               }
            }
         }
      }

      float n = bell(touch, TOUCH, partial);
      if (n > 0 && !left) { // two fingers to the side of the helmet
         n = Math.min(1, n * 1.8F);
         set(m.leftArm, n, -2.35F, 0.62F, 0.12F);
         m.head.yRot += Mth.sin(time * 0.35F) * 0.22F * n;
      }

      m.hat.copyFrom(m.head);
      m.jacket.copyFrom(m.body);
      m.rightSleeve.copyFrom(m.rightArm);
      m.leftSleeve.copyFrom(m.leftArm);
      m.rightPants.copyFrom(m.rightLeg);
      m.leftPants.copyFrom(m.leftLeg);
   }
}
