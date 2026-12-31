package dev.skyforge.ai.mixin;

import dev.skyforge.ai.space.Voyage;
import earth.terrarium.adastra.common.menus.PlanetsMenu;
import net.minecraft.world.entity.player.Player;
import org.spongepowered.asm.mixin.Final;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Pseudo;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/** Opened from a suit, Ad Astra's planet screen lists what that suit can reach. Rockets keep their own reach. */
@Pseudo
@Mixin(value = PlanetsMenu.class, remap = false)
public abstract class PlanetReach {
   @Shadow
   @Final
   protected Player player;

   @Inject(method = "tier", at = @At("HEAD"), cancellable = true)
   private void ai$tier(CallbackInfoReturnable<Integer> cir) {
      int reach = Voyage.reach(player);
      if (reach > 0 && player.getVehicle() == null) {
         cir.setReturnValue(reach);
      }
   }
}
