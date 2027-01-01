package dev.skyforge.ai.mixin;

import dev.skyforge.ai.motion.Charge;
import dev.skyforge.power.PowerSystem;
import dev.skyforge.power.SuitData;
import dev.skyforge.registry.ModContent;
import dev.skyforge.suit.NanoForm;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.SuitHelper;
import dev.skyforge.suit.Weapon;
import dev.skyforge.weapon.Weapons;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.ai.attributes.Attributes;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.EntityHitResult;
import net.minecraft.world.phys.HitResult;
import net.minecraft.world.phys.Vec3;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.Unique;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/** The blaster fires at 50, 75, 100 or 200 percent, by how long it was held, and throws what it hits. */
@Mixin(value = Weapons.class, remap = false)
public abstract class Blaster {
   @Shadow
   private static float boost(ServerPlayer p, float damage) {
      throw new AssertionError();
   }

   @Shadow
   private static HitResult beam(ServerPlayer p, double range, float damage, double knock, Vec3 muzzle, int color, float width, double spread) {
      throw new AssertionError();
   }

   @Shadow
   private static Vec3 muzzle(ServerPlayer p, double side, double down) {
      throw new AssertionError();
   }

   @Shadow
   private static int color(Suit suit) {
      throw new AssertionError();
   }

   @Shadow
   private static Weapon selected(SuitData d, Suit suit) {
      throw new AssertionError();
   }

   @Shadow
   private static boolean isTarget(ServerPlayer p, Entity e) {
      throw new AssertionError();
   }

   @Shadow
   public static void explode(ServerPlayer p, Vec3 at, float power) {
      throw new AssertionError();
   }

   @Inject(method = "release", at = @At("HEAD"), cancellable = true)
   private static void ai$release(ServerPlayer p, SuitData d, Suit suit, CallbackInfo ci) {
      if (dev.skyforge.ai.arms.Guns.release(p, d, suit)) {
         ci.cancel();
         return;
      }
      if (suit == null || !SuitHelper.hasWeapons(p) || d.pulseCooldown > 0 || d.overheated) {
         return;
      }
      boolean cannon = d.form == NanoForm.CANNON;
      if (!cannon && (selected(d, suit) != Weapon.PULSE || d.form == NanoForm.SHIELD)) {
         return;
      }
      ci.cancel();
      int cap = SuitHelper.capacity(p, suit), level = Charge.level(d.chargeTicks);
      float[] cost = cannon ? new float[]{130, 200, 280, 520} : new float[]{40, 70, 115, 260};
      while (level >= 0 && !d.spend(suit, cost[level], cap)) {
         level--;                                          // not enough power for that: the next one down
      }
      if (level < 0) {
         return;
      }
      float power = Charge.PERCENT[level] / 100F;
      Vec3 look = p.getViewVector(1), from = cannon ? muzzle(p, 0.4, 0.4) : muzzle(p, SuitHelper.leftHanded(p) ? -0.35 : 0.35, 0.35);
      HitResult hit = beam(p, cannon ? 64 : 48, boost(p, (cannon ? 24 : 16) * power), 0, from, color(suit), Charge.width(level, cannon), 0);
      if (!cannon && level == 3 && suit != Suit.RIG) {      // both hands at once
         beam(p, 48, 0, 0, muzzle(p, SuitHelper.leftHanded(p) ? 0.35 : -0.35, 0.35), color(suit), Charge.width(level, false), 0);
      }
      Entity struck = hit instanceof EntityHitResult e ? e.getEntity() : null;
      ai$fling(struck, look, power);
      if (level == 3 && hit.getType() != HitResult.Type.MISS) {
         Vec3 at = hit.getLocation();
         for (LivingEntity near : p.serverLevel().getEntitiesOfClass(LivingEntity.class, AABB.ofSize(at, 6, 4, 6), k -> k != p && k != struck && isTarget(p, k))) {
            Vec3 away = near.position().subtract(at);
            ai$fling(near, away.lengthSqr() < 0.01 ? look : away.normalize(), 0.75F);
         }
      }
      dev.skyforge.ai.gear.Steam.boil(p, from, hit.getLocation(), level);
      if (cannon) {
         explode(p, hit.getLocation(), 1.6F + 1.3F * power);
      }
      d.heat += (cannon ? 25 : 15) * power;
      d.pulseCooldown = cannon ? 20 : new int[]{6, 7, 9, 16}[level];
      PowerSystem.sound(p, ModContent.PULSE_FIRE.get(), 0.8F + 0.25F * power, cannon ? 0.6F - 0.08F * power : 1.45F - 0.4F * power);
   }

   /** Between counting how long the trigger has been held and the suit's own weapons. */
   @Inject(method = "tick", at = @At("RETURN"))      // it leaves early when nothing is held, and a burst goes on after that
   private static void ai$guns(ServerPlayer p, SuitData d, Suit suit, CallbackInfo ci) {
      dev.skyforge.ai.arms.Guns.tick(p, d, suit);
   }

   /** Heavy things and well-braced ones move less, the way they do for any other blow. */
   @Unique
   private static void ai$fling(Entity e, Vec3 way, float power) {
      if (e == null) {
         return;
      }
      double give = e instanceof LivingEntity l ? 1 - l.getAttributeValue(Attributes.KNOCKBACK_RESISTANCE) : 1;
      if (give <= 0 || !(e instanceof LivingEntity)) {
         return;
      }
      double flat = Math.max(1.0E-3, Math.sqrt(way.x * way.x + way.z * way.z)), push = (0.35 + 0.75 * power) * give;
      Vec3 now = e.getDeltaMovement();
      e.setDeltaMovement(now.x * 0.4 + way.x / flat * push, Math.max(now.y, (0.12 + 0.2 * power) * give), now.z * 0.4 + way.z / flat * push);
      e.hurtMarked = true;
      e.hasImpulse = true;
   }
}
