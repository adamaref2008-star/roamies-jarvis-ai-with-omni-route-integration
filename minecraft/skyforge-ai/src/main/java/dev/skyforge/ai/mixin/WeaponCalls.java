package dev.skyforge.ai.mixin;

import dev.skyforge.power.SuitData;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.Weapon;
import dev.skyforge.weapon.Weapons;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.phys.HitResult;
import net.minecraft.world.phys.Vec3;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.gen.Invoker;

/** The suit's own aiming, damage and colour, for the blasters we add. */
@Mixin(value = Weapons.class, remap = false)
public interface WeaponCalls {
   @Invoker("beam")
   static HitResult ai$beam(ServerPlayer p, double range, float damage, double knock, Vec3 muzzle, int color, float width, double spread) {
      throw new AssertionError();
   }

   @Invoker("boost")
   static float ai$boost(ServerPlayer p, float damage) {
      throw new AssertionError();
   }

   @Invoker("muzzle")
   static Vec3 ai$muzzle(ServerPlayer p, double side, double down) {
      throw new AssertionError();
   }

   @Invoker("color")
   static int ai$color(Suit suit) {
      throw new AssertionError();
   }

   @Invoker("selected")
   static Weapon ai$selected(SuitData d, Suit suit) {
      throw new AssertionError();
   }
}
