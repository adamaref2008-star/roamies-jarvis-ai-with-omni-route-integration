package dev.skyforge.ai.motion;

import dev.skyforge.client.ClientState;
import dev.skyforge.net.BeamPayload;
import dev.skyforge.net.PosePayload;
import dev.skyforge.ai.arms.Gun;
import dev.skyforge.ai.arms.Guns;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.SuitHelper;
import java.util.HashMap;
import java.util.Map;
import net.minecraft.client.Minecraft;
import net.minecraft.client.model.PlayerModel;
import net.minecraft.client.model.geom.ModelPart;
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
   static final int SWING = 11, GROW = 28, ROCKET = 14, TOUCH = 24, FOLD = 12, ENGAGE = 44, RELEASE = 18;
   private static final Map<Integer, Motion> ALL = new HashMap<>();

   public final Flight flight = new Flight();
   /** Which cut of the three this is, and how many ticks of it are left. */
   int cut = 3, before = -1, span = SWING, swing, grow, rocket, touch, fold, engage, release;
   boolean auto;
   net.minecraft.world.phys.Vec3 work;
   private int roped;
   private net.minecraft.world.phys.Vec3 anchor;
   private float hang, hangOld, climb, climbOld, ready, readyOld;
   private final dev.skyforge.ai.arms.Combo combo = new dev.skyforge.ai.arms.Combo();
   /** Where the last cut had got to when this one began. */
   float beforeAt;
   float kick, kickOld, aim, aimOld;
   /** The other arm's own recoil, the blade held across the body, and both arms levelled. */
   float offKick, offKickOld, guard, guardOld, pair, pairOld;
   /** What the arm has turned into, or the palm when it is an arm. */
   Gun form = Gun.PALM;
   private float whip;
   private int vent;
   private int lastSwing, lastHurt;
   private boolean swung;
   private double lastPace;

   public static Motion of(LivingEntity e) {
      return ALL.computeIfAbsent(e.getId(), k -> new Motion());
   }

   public static void clear() {
      ALL.clear();
      Crash.clear();
      Blow.clear();
      Shots.clear();
      Scan.clear();
   }

   static void tick(Minecraft mc) {
      Blow.tick();
      for (Player p : mc.level.players()) {
         of(p).player(mc, p);
      }
      if (mc.level.getGameTime() % 200 == 0) {
         ALL.keySet().removeIf(id -> mc.level.getEntity(id) == null);
      }
   }

   private void player(Minecraft mc, Player p) {
      PosePayload pose = ClientState.POSES.get(p.getId());
      kickOld = kick;
      aimOld = aim;
      whip = (whip - kick * 0.42F) * 0.6F;               // a spring: back hard, forward a little too far, then still
      kick += whip;
      if (Math.abs(kick) + Math.abs(whip) < 0.01F) {
         kick = whip = 0;
      }
      if (vent > 0 && --vent > 2 && vent % 2 == 0) {     // the forearm lets the heat out after a big one
         Vec3 look = p.getViewVector(1), right = Vec3.directionFromRotation(0, p.getYRot() + 90);
         boolean own = p == mc.player && mc.options.getCameraType().isFirstPerson();
         Vec3 arm = p.getEyePosition().add(right.scale(SuitHelper.leftHanded(p) ? -0.38 : 0.38)).add(0, own ? -0.5 : -0.25, 0).add(look.scale(own ? 0.55 : 0.3));
         Puffs.add(arm, right.scale(SuitHelper.leftHanded(p) ? -0.05 : 0.05).add(0, 0.05, 0), 0.008F, 0.035F, 0.2F, 14, 0, 0.95F, 0.4F);
      }
      swing = Math.max(0, swing - 1);
      grow = Math.max(0, grow - 1);
      rocket = Math.max(0, rocket - 1);
      touch = Math.max(0, touch - 1);
      fold = Math.max(0, fold - 1);
      engage = Math.max(0, engage - 1);
      release = Math.max(0, release - 1);
      if (roped == 1) {
         flight.fall();
      }
      roped = Math.max(0, roped - 1);
      hangOld = hang;
      climbOld = climb;
      readyOld = ready;
      hang += ((roped > 0 ? 1 : 0) - hang) * 0.3F;
      boolean wall = !p.onGround() && p.onClimbable() && dev.skyforge.ai.gear.Running.has(p, "climb");
      climb += ((wall ? 1 : 0) - climb) * 0.35F;
      if (p == mc.player) {
         boolean on = dev.skyforge.ai.NanoPilot.on();
         if (on != auto) {
            auto = on;
            engage = on ? ENGAGE : 0;
            release = on ? 0 : RELEASE;
            sound(p, on ? dev.skyforge.registry.ModContent.CORE_ON.get() : dev.skyforge.registry.ModContent.SHUTDOWN.get(), 0.6F, on ? 1.5F : 1.7F);
         }
         work = dev.skyforge.ai.NanoPilot.working(mc.player);
      }
      Crash.jets(p, flight);
      boolean powered = SuitHelper.powered(p);
      boolean firing = pose != null && pose.firing();
      Gun held = powered ? Guns.of(p) : Gun.PALM, now = held.form() ? held : Gun.PALM;
      if (now != form) {                         // the arm comes up while the new weapon builds; the last one is flicked away
         fold = now == Gun.PALM ? FOLD : 0;
         grow = now == Gun.PALM || p.tickCount < 20 ? 0 : GROW;
         form = now;
      }
      boolean edge = held.edged();
      guardOld = guard;
      pairOld = pair;
      offKickOld = offKick;
      offKick = offKick < 0.01F ? 0 : offKick * 0.66F;
      guard += ((edge && firing && swing == 0 ? 1 : 0) - guard) * 0.45F;
      pair += ((held == dev.skyforge.ai.arms.Gun.DUAL && firing ? 1 : 0) - pair) * 0.5F;
      if (edge && guard > 0.5F && p.hurtTime > lastHurt) {            // it took the blow
         kick = 0.6F;
         Vec3 at = p.getEyePosition().add(Vec3.directionFromRotation(0, p.yBodyRot).scale(0.7)).add(0, -0.4, 0);
         Shots.ring(at, Vec3.directionFromRotation(0, p.yBodyRot), color(p), 0.05F, 0.9F, 7);
      }
      firing &= !edge;
      aim += ((firing ? 1 : 0) - aim) * 0.5F;
      ready += ((heavy() && grow == 0 ? 1 : 0) - ready) * 0.2F;
      lastHurt = p.hurtTime;

      boolean fresh = p.swinging && (!swung || p.swingTime < lastSwing);
      swung = p.swinging;
      lastSwing = p.swingTime;
      if (fresh && powered && cuts(p)) {
         before = swing > 0 ? cut : -1;                                     // no jump in the middle of a chain: one runs into the next
         beforeAt = cutAt(0);
         boolean grown = held.edged() && p.getMainHandItem().isEmpty(), up = pose != null && pose.flying();
         cut = !grown ? (cut + 1) % 4 : combo.swing(held, mc.level.getGameTime(), pose != null && pose.firing() && pose.charge() >= dev.skyforge.ai.arms.Combo.FULL, !up && !p.onGround() && !p.isInWater() && !p.onClimbable(),
            up && pose.boosting()).ordinal();
         span = swing = cut == 8 ? 15 : cut == 6 || cut == 9 ? 13 : SWING;
         sound(p, SoundEvents.PLAYER_ATTACK_SWEEP, cut == 8 ? 0.9F : 0.55F, cut == 8 ? 0.7F : cut == 7 ? 0.8F : 1.1F + cut % 4 * 0.12F);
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

   /** Is there an edge in this hand? The suit's own blade, or a sword or axe. */
   private boolean cuts(Player p) {
      ItemStack held = p.getMainHandItem();
      return held.isEmpty() ? form.edged() : held.is(ItemTags.SWORDS) || held.is(ItemTags.AXES);
   }

   static int color(LivingEntity e) {
      Suit s = SuitHelper.active(e);
      return s == null ? 0x70E8FF : dev.skyforge.client.SuitRender.glowColor(s);
   }

   /** A shot left from near this player's hand. */
   static void shot(BeamPayload b) {
      Minecraft mc = Minecraft.getInstance();
      boolean rope = b.color() == dev.skyforge.ai.gear.Running.ROPE;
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
         if (ShoulderLook.fired(who, b)) {
            return;
         }
         Motion m = of(who);
         if (rope) {
            m.roped = 4;
            m.anchor = b.to();
            return;
         }
         if (b.color() == dev.skyforge.ai.gear.Running.CHARGE || b.color() == dev.skyforge.ai.gear.Running.SUNBEAM) {
            Seam.lit(who, b);
            return;
         }
         float w = b.width();
         if (w == Gun.JUMP) {
            return;
         }
         dev.skyforge.ai.arms.Gun gun = dev.skyforge.ai.arms.Gun.of(w);
         if (gun != null) {
            int arm = gun == dev.skyforge.ai.arms.Gun.DUAL ? Arsenal.other(who, b) : gun == dev.skyforge.ai.arms.Gun.FLOAT ? Hover.which(who, b) : 0;
            Arsenal.of(who).fired(gun, gun.level(w), arm);
            if (gun == dev.skyforge.ai.arms.Gun.DUAL && arm == 1) {
               m.offKick = Math.max(m.offKick, 0.5F);
               return;
            }
            float[] hard = {0, 0.6F, 1.5F, 0.28F, 1.35F, 0.5F, 0.07F, 1.8F, 0, 0.5F, 0.16F, 0, 0, 0, 0.45F};
            m.kick = Math.max(m.kick, hard[gun.ordinal()]);
            m.whip = 0;
            if (gun == dev.skyforge.ai.arms.Gun.PLASMA || gun == dev.skyforge.ai.arms.Gun.PARTICLE || gun == dev.skyforge.ai.arms.Gun.CANNON) {
               Blow.rock(who, b, gun == dev.skyforge.ai.arms.Gun.PLASMA ? 2 : gun == dev.skyforge.ai.arms.Gun.CANNON ? Math.max(1, gun.level(w)) : gun.level(w));
            }
            return;
         }
         float k = w == 0 ? 0.1F : w <= 0.021F ? 0.42F : w <= 0.036F ? 0.12F : w >= 0.29F ? 0.3F : w > 0.2F ? 1.7F : 0.65F + w * 5;
         int level = Charge.of(w);
         if (level >= 0) {
            k = new float[]{0.55F, 0.8F, 1.1F, 1.7F}[level] + (w > 0.2F ? 0.3F : 0);
            Blow.shot(who, b, level);
         }
         m.kick = Math.max(m.kick, k);
         m.whip = 0;
         if (level >= 2) {
            m.vent = level * 7;
         }
      }
   }

   /** The taut cable of everyone who is swinging, from the raised hand to the hook. */
   static void lines(com.mojang.blaze3d.vertex.VertexConsumer vc, com.mojang.blaze3d.vertex.PoseStack pose, float partial, Vec3 cam) {
      Minecraft mc = Minecraft.getInstance();
      for (Player p : mc.level.players()) {
         Motion m = ALL.get(p.getId());
         if (m == null || m.roped == 0 || m.anchor == null) {
            continue;
         }
         boolean own = p == mc.player && mc.options.getCameraType().isFirstPerson();
         Vec3 right = Vec3.directionFromRotation(0, own ? p.getViewYRot(partial) + 90 : Mth.rotLerp(partial, p.yBodyRotO, p.yBodyRot) + 90);
         Vec3 hand = p.getPosition(partial).add(right.scale(0.36)).add(0, own ? 1.3 : 2.05, 0).subtract(cam), hook = m.anchor.subtract(cam);
         dev.skyforge.client.Draw.beam(vc, pose, hand, hook, 0.035F, dev.skyforge.ai.gear.Running.ROPE, 0.9F);
         dev.skyforge.client.Draw.beam(vc, pose, hand, hook, 0.014F, 0xFFFFFF, 0.9F);
      }
   }

   /** A guard went up at the right moment: the blow bounces off, with light where it did. */
   public static void parried(int id) {
      Minecraft mc = Minecraft.getInstance();
      if (mc.level == null || !(mc.level.getEntity(id) instanceof Player p)) {
         return;
      }
      Motion m = of(p);
      m.kick = Math.max(m.kick, 1.1F);
      m.whip = 0;
      Arsenal.of(p).back[1] = 1;
      Vec3 ahead = Vec3.directionFromRotation(0, p.getYRot()), at = p.getEyePosition().add(ahead.scale(0.9)).add(0, -0.3, 0);
      Shots.ring(at, ahead, 0xFFFFFF, 0.05F, 1.1F, 6);
      Shots.ring(at, ahead, color(p), 0.1F, 1.9F, 10);
      for (int i = 0; i < 16; i++) {
         Puffs.spark(at, ahead.scale(0.12).add(p.getRandom().nextGaussian() * 0.12, p.getRandom().nextGaussian() * 0.12 + 0.04, p.getRandom().nextGaussian() * 0.12), i % 2 == 0 ? 0xFFFFFF : color(p));
      }
   }

   static void launched(LivingEntity e) {
      Motion m = of(e);
      m.rocket = ROCKET;
      ShoulderLook.launched(e);
      m.kick = Math.max(m.kick, 0.8F);
   }

   static void sound(Player p, net.minecraft.sounds.SoundEvent s, float volume, float pitch) {
      p.level().playLocalSound(p.getX(), p.getY(), p.getZ(), s, SoundSource.PLAYERS, volume, pitch, false);
   }

   // ── how far along things are, 0 to 1 ──
   float cutAt(float partial) {
      return swing == 0 ? 0 : Mth.clamp((span - swing + partial) / span, 0, 1);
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

   /** Too much weapon for one hand. */
   private boolean heavy() {
      return form == Gun.CANNON || form == Gun.BARRELS;
   }

   /** In the middle of a weapon move, a climb or anything else of the suit's that uses the limbs. */
   boolean acting() {
      return swing > 0 || grow > 0 || rocket > 0 || touch > 0 || fold > 0 || engage > 0 || aim > 0.05F || kick > 0.05F || hang > 0.02F || climb > 0.02F || ready > 0.05F || kick < -0.03F;
   }

   private static float smooth(float k) {
      return k * k * (3 - 2 * k);
   }

   /** One strike. {@code c} is how far the edge has travelled, {@code h} how much of the body is in it. */
   private static void slash(PlayerModel<?> m, int cut, float h, float c, boolean still, boolean two) {
      boolean left = cut == 4 || cut == 5;
      ModelPart a = left ? m.leftArm : m.rightArm, b = left ? m.rightArm : m.leftArm;
      int s = left ? -1 : 1;
      float rest = two ? 0.25F : 0.7F;          // a second blade stays up, ready to follow
      switch (cut) {
         case 0, 4 -> { // flat, right to left
            set(a, h, -1.42F, s * Mth.lerp(c, 1.15F, -1.05F), s * 0.1F);
            set(b, h * rest, 0.4F, 0, s * -0.5F);
            twist(m, s * Mth.lerp(c, 0.55F, -0.5F) * h);
         }
         case 1, 5 -> { // low on the left, up and out to the right
            set(a, h, Mth.lerp(c, -0.65F, -2.25F), s * Mth.lerp(c, -1F, 0.85F), 0);
            set(b, h * rest, -0.4F, s * 0.2F, s * -0.35F);
            twist(m, s * Mth.lerp(c, -0.5F, 0.5F) * h);
         }
         case 3 -> { // straight through, the whole body behind it
            set(a, h, Mth.lerp(c, -0.75F, -1.57F) + m.head.xRot * 0.8F, Mth.lerp(c, 0.55F, -0.12F), 0);
            a.z += Mth.lerp(c, 2.5F, -3) * h;
            set(b, h * 0.8F, 0.75F, 0, -0.45F);
            twist(m, Mth.lerp(c, 0.7F, -0.6F) * h);
            if (still) {
               m.body.xRot += Mth.lerp(c, -0.08F, 0.2F) * h;
               step(m, h, 0.6F * Math.max(0, c));
            }
         }
         case 6 -> { // both, from wide open to crossed
            set(a, h, Mth.lerp(c, -1.75F, -1.25F), Mth.lerp(c, 1.25F, -0.75F), 0.1F);
            set(b, h, Mth.lerp(c, -1.75F, -1.4F), Mth.lerp(c, -1.25F, 0.75F), -0.1F);
            twist(m, 0);
            if (still) {
               m.body.xRot += Mth.lerp(c, -0.2F, 0.28F) * h;
               step(m, h, 0.55F * Math.max(0, c));
            }
         }
         case 7 -> { // the shield, with the shoulder behind it
            set(b, h, Mth.lerp(c, -1.05F, -1.55F), Mth.lerp(c, 1.1F, 0.5F), 0);
            b.z += Mth.lerp(c, 2, -3.5F) * h;
            set(a, h * 0.7F, 0.6F, 0, 0.5F);
            twist(m, Mth.lerp(c, -0.5F, 0.55F) * h);
            if (still) {
               m.body.xRot += Mth.lerp(c, -0.05F, 0.24F) * h;
               step(m, h, -0.55F * Math.max(0, c));
            }
         }
         case 8 -> { // all the way round
            set(a, h, -1.5F, Mth.lerp(c, 1.5F, -1.5F), 0.05F);
            if (two) {
               set(b, h, -1.4F, Mth.lerp(c, 0.9F, -1.4F), -0.05F);
            } else {
               set(b, h * 0.9F, 0.2F, 0, -1);
            }
            twist(m, Mth.lerp(c, 0.95F, -0.95F) * h);
            if (still) {
               m.body.xRot += 0.12F * h;
               set(m.leftLeg, h * 0.8F, -0.35F, 0, -0.18F);
               set(m.rightLeg, h * 0.8F, 0.35F, 0, 0.18F);
            }
         }
         default -> { // over the top; from the air with the knees up and both hands
            float x = Mth.lerp(c, -3.05F, -0.45F);
            set(a, h, x, -0.12F, 0);
            boolean dive = cut == 9;
            set(b, h * (dive ? 1 : 0.5F), dive ? x : -0.6F, dive ? 0.12F : 0, 0);
            if (still) {
               m.body.xRot += Mth.lerp(c, -0.15F, 0.42F) * h;
               if (dive) {
                  set(m.leftLeg, h * 0.8F, Mth.lerp(c, 0.5F, -1.1F), 0, 0);
                  set(m.rightLeg, h * 0.8F, Mth.lerp(c, 0.75F, 0.2F), 0, 0);
               } else {
                  step(m, h, 0.47F);
               }
            }
         }
      }
   }

   private static void step(PlayerModel<?> m, float h, float far) {
      set(m.leftLeg, h * 0.7F, -far, 0, 0);
      set(m.rightLeg, h * 0.7F, far, 0, 0);
   }

   public void apply(PlayerModel<?> m, LivingEntity e, float partial) {
      PosePayload pose = ClientState.POSES.get(e.getId());
      if (pose == null || !SuitHelper.powered(e) || flight.crashing()) {
         return;
      }
      boolean still = !pose.flying(), left = SuitHelper.leftHanded(e);
      ModelPart gun = left ? m.leftArm : m.rightArm, other = left ? m.rightArm : m.leftArm;
      int s = left ? -1 : 1;
      float time = e.tickCount + partial, k = Mth.lerp(partial, kickOld, kick), a = Mth.lerp(partial, aimOld, aim);

      if (still && swing == 0 && grow == 0 && form.edged()) {
         float ease = 0.55F * (1 - Mth.lerp(partial, guardOld, guard)), breath = Mth.sin(time * 0.08F) * 0.03F;
         set(gun, ease, -0.5F + breath, s * 0.1F, s * 0.16F);
         if (form == Gun.TWIN) {
            set(other, ease, -0.62F - breath, s * -0.1F, s * -0.2F);
         } else if (form == Gun.WARD) {                                     // the shield carried in front, ready to come up
            set(other, ease * 1.5F, -0.78F - breath, s * 0.42F, 0);
         }
      }
      float rest = Mth.lerp(partial, readyOld, ready) * (1 - a);
      if (still && swing == 0 && rest > 0.02F) {
         float breath = Mth.sin(time * 0.09F) * 0.04F;
         // the barrel held low across the body, the other hand under it
         set(gun, rest * 0.7F, -0.75F + breath, s * -0.35F, 0);
         set(other, rest * 0.7F, -0.95F + breath, s * 0.6F, 0);
      }
      float look = Arsenal.looking(e, partial);
      if (look > 0.02F && still && swing == 0) {       // the forearm brought up in front of the eyes and turned over
         float turn = Mth.sin(time * 0.11F) * 0.22F;
         set(gun, look, -1.45F, s * -0.62F, s * (0.25F + turn));
         set(other, look * 0.85F, -0.95F, s * 0.72F, 0);
         m.head.xRot = Mth.lerp(look, m.head.xRot, 0.42F);
         m.head.yRot = Mth.lerp(look * 0.7F, m.head.yRot, m.body.yRot + s * 0.25F);
      }
      // folding a weapon away: a flick of the wrist, down and out
      float f = bell(fold, FOLD, partial);
      if (f > 0 && grow == 0 && swing == 0) {
         set(gun, f, -0.7F, s * 0.4F, s * 0.7F);
      }
      float line = Mth.lerp(partial, hangOld, hang), up2 = Mth.lerp(partial, climbOld, climb);
      if (line > 0.02F) {                       // hanging from the cable: one arm up the line, legs together behind
         float sway = Mth.sin(time * 0.12F) * 0.08F;
         set(m.rightArm, line, -2.95F, 0, -0.12F);
         set(m.leftArm, line * 0.8F, 0.35F + sway, 0, -0.55F);
         set(m.rightLeg, line, 0.38F + sway, 0, 0.02F);
         set(m.leftLeg, line, 0.38F + sway, 0, -0.02F);
      } else if (up2 > 0.02F) {                 // hand over hand up a wall
         float pull = Mth.sin((float)e.getY() * 3.4F);
         set(m.rightArm, up2, -2.35F + pull * 0.5F, 0, 0.18F);
         set(m.leftArm, up2, -2.35F - pull * 0.5F, 0, -0.18F);
         set(m.rightLeg, up2, -0.55F - pull * 0.45F, 0.25F, 0);
         set(m.leftLeg, up2, -0.55F + pull * 0.45F, -0.25F, 0);
      }
      float open = Seam.open(e, partial);
      if (open > 0.02F) {                       // chest first: both arms thrown back while the seam burns
         float shiver = Mth.sin(time * 2.9F) * 0.03F * open;
         set(m.rightArm, open, 0.75F + shiver, 0, 0.85F);
         set(m.leftArm, open, 0.75F - shiver, 0, -0.85F);
         if (still) {
            m.body.xRot -= open * 0.12F;
            set(m.rightLeg, open * 0.8F, -0.35F, 0, 0.08F);
            set(m.leftLeg, open * 0.8F, 0.35F, 0, -0.08F);
         }
      }
      // the new shape growing out of the arm: hold it up and turn it over
      float g = bell(grow, GROW, partial);
      if (g > 0) {
         // the other hand runs down the arm as the weapon builds behind it
         float run = Mth.clamp((GROW - grow + partial) / GROW, 0, 1);
         set(gun, g, -1.55F, s * (-0.35F + (1 - g) * 1.2F), s * 0.35F);
         set(other, g, -1.35F, s * Mth.lerp(run, 1.05F, 0.35F), 0);
         m.head.xRot = Mth.lerp(g, m.head.xRot, 0.3F);
      }

      // aiming: the off hand steadies a cannon, or balances
      if (a > 0.05F) {
         boolean heavy = heavy();
         set(other, a * 0.85F, heavy ? -1.35F + m.head.xRot : 0.35F, heavy ? s * 0.6F : 0, heavy ? 0 : s * -0.4F);
         float full = Math.min(1, pose.charge() / 30F), hum = full * 0.035F;
         if (!heavy && full > 0.02F) {     // the elbow draws back as it fills; for the last step the other hand holds the wrist
            float grip = Mth.clamp((full - 0.45F) / 0.4F, 0, 1);
            grip = grip * grip * (3 - 2 * grip);
            gun.z += full * 1.6F * a;
            gun.xRot += full * 0.1F * a;
            set(other, grip * a, -1.3F + m.head.xRot * 0.8F, s * 0.78F, 0);
            m.body.xRot += still ? full * 0.07F * a : 0;
         }
         gun.xRot += Mth.sin(time * 2.7F) * hum;
         gun.yRot += Mth.cos(time * 3.1F) * hum;
         if (still) {
            twist(m, s * (0.22F + 0.14F * full) * a);
         }
      }
      if (Math.abs(k) > 0.02F) {
         float snap = Math.min(1.6F, k);
         gun.xRot -= snap * 0.62F;
         gun.z += snap * 2.2F;
         m.head.xRot -= snap * 0.09F;
         m.body.xRot -= still ? snap * 0.07F : 0;
      }

      float jolt = Blow.recoil(e, partial);
      if (still && Math.abs(jolt) > 0.02F) {      // one foot slides back to catch it, the off arm swings out
         float hold = Math.min(1, Math.abs(jolt) * 1.6F);
         set(left ? m.rightLeg : m.leftLeg, hold, -0.42F * Math.min(1, jolt * 1.4F), 0, 0);
         set(left ? m.leftLeg : m.rightLeg, hold, 0.55F * Math.min(1, jolt * 1.4F), 0, 0);
         if (!heavy() && jolt < 0.9F) {
            other.zRot += s * 0.5F * jolt;
         }
      }

      float two = Mth.lerp(partial, pairOld, pair), hold2 = Mth.lerp(partial, guardOld, guard);
      if (two > 0.02F) {                        // both arms level, each with its own kick
         float back = Mth.lerp(partial, offKickOld, offKick);
         set(other, two, gun.xRot + Math.min(1.6F, k) * 0.62F - back * 0.62F, -gun.yRot * 0.6F, 0);
         other.z += back * 2.2F;
         if (still) {
            twist(m, 0);
         }
      }
      if (form == Gun.BOW && a > 0.02F) {       // the other hand on the string, going back with it
         float pull = Mth.clamp(pose.charge() / 30F, 0, 1);
         set(other, a, -1.5F + m.head.xRot * 0.8F, s * Mth.lerp(pull, 0.62F, 0.95F) + gun.yRot * 0.6F, 0);
         other.z += a * pull * 2.6F;
         if (still) {
            twist(m, s * -0.35F * a);
            other.z += a * pull * 2.6F;
         }
      }
      if (hold2 > 0.02F && swing == 0) {        // the blade across the body, the other hand behind it
         if (form == Gun.WARD) {                // the shield in front of everything, the blade drawn back beside it
            set(other, hold2, -1.5F - k * 0.2F, s * 0.72F, 0);
            set(gun, hold2, 0.15F, s * 0.1F, s * 0.35F);
            if (still) {
               m.body.xRot += 0.12F * hold2;
            }
         } else if (form == Gun.TWIN) {         // one crossed over the other
            set(gun, hold2, -1.38F - k * 0.25F, s * -0.72F, s * 0.3F);
            set(other, hold2, -1.5F - k * 0.25F, s * 0.72F, s * -0.3F);
         } else {
            set(gun, hold2, -1.32F - k * 0.25F, s * -0.95F, s * 0.25F);
            set(other, hold2 * 0.9F, -1.05F, s * 0.7F, 0);
         }
         if (still) {
            set(left ? m.leftLeg : m.rightLeg, hold2 * 0.7F, 0.4F, 0, 0);
            set(left ? m.rightLeg : m.leftLeg, hold2 * 0.7F, -0.34F, 0, 0);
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

      float t = cutAt(partial), h = hold(t);
      if (h > 0) {
         if (before >= 0 && t < 0.25F) {        // still coming out of the one before
            slash(m, before, hold(beforeAt) * (1 - t / 0.25F), strike(beforeAt), still, form == Gun.TWIN);
            h = smooth(t / 0.25F);
         }
         slash(m, cut, h, strike(t), still, form == Gun.TWIN);
      }

      float n = bell(touch, TOUCH, partial);
      if (n > 0 && !left) { // two fingers to the side of the helmet
         n = Math.min(1, n * 1.8F);
         set(m.leftArm, n, -2.35F, 0.62F, 0.12F);
         m.head.yRot += Mth.sin(time * 0.35F) * 0.22F * n;
      }

      // the autopilot waking up: a hand to the chest, the head drops, then it all snaps upright
      float w = engage == 0 ? 0 : Mth.clamp((ENGAGE - engage + partial) / ENGAGE, 0, 1);
      if (w > 0) {
         float down = Mth.clamp(w * 5, 0, 1) * Mth.clamp((0.62F - w) / 0.12F, 0, 1), wide = Mth.clamp((w - 0.55F) / 0.1F, 0, 1) * Mth.clamp((1 - w) / 0.25F, 0, 1);
         set(m.rightArm, down, -1.0F, -0.75F, 0);
         set(m.leftArm, down, 0.1F, 0, -0.12F);
         m.head.xRot = Mth.lerp(down, m.head.xRot, 0.6F);
         set(m.rightArm, wide, 0.25F, 0, 0.75F);
         set(m.leftArm, wide, 0.25F, 0, -0.75F);
         m.head.xRot = Mth.lerp(wide, m.head.xRot, -0.25F);
      } else if (auto && work != null) {        // building: one palm to the work, the other hand keeping the plan
         set(m.rightArm, 1, -1.5F + m.head.xRot + Mth.sin(time * 0.5F) * 0.06F, m.head.yRot - 0.08F, 0);
         set(m.leftArm, 0.8F, -1.0F, 0.55F + Mth.sin(time * 0.16F) * 0.1F, 0);
      }

      m.hat.copyFrom(m.head);
      m.jacket.copyFrom(m.body);
      m.rightSleeve.copyFrom(m.rightArm);
      m.leftSleeve.copyFrom(m.leftArm);
      m.rightPants.copyFrom(m.rightLeg);
      m.leftPants.copyFrom(m.leftLeg);
   }
}
