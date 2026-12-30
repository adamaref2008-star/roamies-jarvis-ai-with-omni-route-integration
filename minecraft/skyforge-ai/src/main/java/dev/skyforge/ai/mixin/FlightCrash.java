package dev.skyforge.ai.mixin;

import dev.skyforge.ai.motion.Crash;
import dev.skyforge.client.FlightController;
import net.minecraft.client.player.LocalPlayer;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.phys.Vec3;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

@Mixin(value = FlightController.class, remap = false)
public abstract class FlightCrash {
   @Shadow
   private static Vec3 velocity;
   @Shadow
   private static Vec3 push;
   @Shadow
   private static int gear;

   @Inject(method = "travel", at = @At("HEAD"), cancellable = true)
   private static void ai$tumble(Player player, CallbackInfoReturnable<Boolean> cir) {
      if (Crash.stunned() && player instanceof LocalPlayer p && FlightController.flying(p) && !p.isPassenger()) {
         velocity = Crash.fall(p, velocity);
         push = Vec3.ZERO;
         gear = 0;
         cir.setReturnValue(true);
      }
   }

   @Inject(method = "travel", at = @At(value = "INVOKE", target = "Lnet/minecraft/client/player/LocalPlayer;move(Lnet/minecraft/world/entity/MoverType;Lnet/minecraft/world/phys/Vec3;)V", shift = At.Shift.AFTER), cancellable = true)
   private static void ai$hit(Player player, CallbackInfoReturnable<Boolean> cir) {
      Vec3 back = Crash.hit((LocalPlayer)player, velocity);
      if (back != null) {
         velocity = back;
         push = Vec3.ZERO;
         gear = 0;
         player.setDeltaMovement(back);
         player.fallDistance = 0;
         cir.setReturnValue(true);
      }
   }
}
