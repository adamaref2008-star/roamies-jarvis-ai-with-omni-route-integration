package dev.skyforge.ai.mixin;

import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;
import dev.skyforge.ai.forge.Blueprint;
import dev.skyforge.ai.forge.Forge;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.SuitHelper;
import dev.skyforge.weapon.Weapons;
import net.minecraft.server.level.ServerPlayer;

@Mixin(value = Weapons.class, remap = false)
public abstract class WeaponTune {
   @Inject(method = "color", at = @At("HEAD"), cancellable = true)
   private static void ai$color(Suit suit, CallbackInfoReturnable<Integer> cir) {
      if (Forge.slot(suit) >= 0) {
         Blueprint b = Forge.of(suit);
         cir.setReturnValue(b == null ? 0x7FE8FF : b.glow);
      }
   }

   @Inject(method = "boost", at = @At("RETURN"), cancellable = true)
   private static void ai$boost(ServerPlayer p, float damage, CallbackInfoReturnable<Float> cir) {
      Blueprint b = Forge.of(SuitHelper.active(p));
      if (b != null) {
         cir.setReturnValue(cir.getReturnValue() * b.damageScale());
      }
      float force = dev.skyforge.ai.gear.Gear.force(p);
      if (force > 0) {
         cir.setReturnValue(cir.getReturnValue() * (1 + 0.15F * force));
      }
   }
}
