package dev.skyforge.ai.space;

import dev.skyforge.power.PowerSystem;
import dev.skyforge.power.SuitData;
import dev.skyforge.registry.ModContent;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.SuitHelper;
import net.minecraft.core.BlockPos;
import net.minecraft.core.particles.ParticleTypes;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.level.Level;

/** How hot or cold it is outside, and what that does to a suit. Both sides work it out the same way. */
public final class Climate {
   public static final float COLD = -25, HOT = 60;

   private Climate() {
   }

   /** Degrees Celsius around someone: the planet's own on Ad Astra's worlds, else biome, height, night and fire. */
   public static float outside(LivingEntity e) {
      Level level = e.level();
      if (e.isInLava()) {
         return 1100;
      }
      BlockPos at = e.blockPosition();
      float t = Stars.temperature(level);
      boolean planet = !Float.isNaN(t);
      if (!planet) {
         if (level.dimensionType().ultraWarm()) {
            t = 74;
         } else if (level.dimension() == Level.END) {
            t = -30;
         } else {
            float b = level.getBiome(at).value().getBaseTemperature();
            t = b < 0.15F ? -9 + (b + 0.5F) * 12 : 3 + b * 20;
            t -= (float)Math.max(0, e.getY() - 90) * 0.24F;
            if (level.getDayTime() % 24000 > 13000) {
               t -= b > 1.5F ? 16 : 6;
            }
            if (level.isRaining()) {
               t -= 4;
            }
         }
      }
      if (e.isOnFire()) {
         t = Math.max(t, 0) + 260;
      }
      return e.isInWater() && !planet ? Mth.clamp(t, 2, 18) : t;
   }

   public static String words(float t) {
      return Math.round(t) + "\u00B0C";
   }

   /** Suits with heaters or a sealed shell feel the cold in their battery, the rest in their thrusters. */
   private static boolean warm(ServerPlayer p, Suit suit) {
      return suit.iceAltitude < 0 || suit.nano() || SuitHelper.upgrades(p).antiIce();
   }

   /** Runs after the suit's own tick, which lets frost and heat go down by themselves. */
   static void tick(ServerPlayer p) {
      Suit suit = SuitHelper.powered(p) ? SuitHelper.active(p) : null;
      if (suit == null || suit == Suit.RIG || p.isSpectator()) {
         return;
      }
      SuitData d = PowerSystem.data(p);
      int cap = SuitHelper.capacity(p, suit);
      float t = outside(p);
      if (t < COLD && !p.isInWater()) {
         float bite = Mth.clamp((COLD - t) / 240, 0.02F, 1);
         boolean warm = warm(p, suit);
         // a voyage keeps the jets hot, so climbing out of the sky never freezes them
         float most = warm || Voyage.on(p) ? 18 + 30 * bite : p.getAbilities().instabuild ? 55 : 100;
         if (d.frost < most) {
            d.frost = Math.min(most, d.frost + 0.8F + 0.15F + bite * 0.5F);
         }
         if (warm && !p.getAbilities().instabuild) {
            d.setEnergy(suit, d.energy(suit, cap) - 0.05F - 0.25F * bite, cap);
         }
      }
      if (t > HOT) {
         float most = t > 1000 ? 100 : Mth.clamp((t - HOT) / 5.5F, 0, 72);
         if (suit == Suit.CINDER) {
            most = 0;
         } else if (suit.nano()) {
            most *= 0.6F;
         }
         if (d.heat < most) {
            d.heat = Math.min(most, d.heat + (t > 1000 ? 1.8F : 0.8F));
         }
      }
      // hot metal into water: a burst of steam, and the core is cool again
      if (p.isInWater() && d.heat > 45) {
         d.heat -= 6;
         if (p.tickCount % 3 == 0) {
            p.serverLevel().sendParticles(ParticleTypes.CLOUD, p.getX(), p.getY() + 1, p.getZ(), 10, 0.4, 0.7, 0.4, 0.05);
         }
         if (p.tickCount % 12 == 0) {
            PowerSystem.sound(p, SoundEvents.FIRE_EXTINGUISH, 0.7F, 0.9F);
         }
      }
      if (d.frost > 60 && p.tickCount % 50 == 0) {
         PowerSystem.sound(p, ModContent.SERVO.get(), 0.4F, 0.5F);
      }
   }
}
