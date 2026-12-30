package dev.skyforge.ai.mixin;

import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import dev.skyforge.ai.forge.CoreFit;
import dev.skyforge.power.CoreItem;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.item.ItemStack;

@Mixin(value = CoreItem.class, remap = false)
public abstract class CoreSwap {
   @Inject(method = "install", at = @At("HEAD"), cancellable = true)
   private static void ai$install(ServerPlayer p, ItemStack held, CallbackInfoReturnable<Boolean> cir) {
      if (CoreFit.ours(p, held)) {
         cir.setReturnValue(CoreFit.install(p, held));
      }
   }

   @Inject(method = "toggle", at = @At("HEAD"), cancellable = true)
   private static void ai$toggle(ServerPlayer p, CallbackInfo ci) {
      if (CoreFit.eject(p)) {
         ci.cancel();
      }
   }
}
