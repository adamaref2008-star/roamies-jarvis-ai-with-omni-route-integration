package dev.skyforge.ai.mixin;

import dev.skyforge.ai.motion.SuitUp;
import dev.skyforge.client.Fx;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.EquipmentSlot;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

@Mixin(value = Fx.class, remap = false)
public abstract class NoRegrow {
   @Inject(method = "revealFrame", at = @At("HEAD"), cancellable = true)
   private static void ai$welded(Entity e, EquipmentSlot slot, CallbackInfoReturnable<Integer> cir) {
      if (SuitUp.welded(e)) {
         cir.setReturnValue(-1);
      } else if (e instanceof net.minecraft.world.entity.player.Player p) {
         cir.setReturnValue(dev.skyforge.ai.motion.Loom.frame(p, slot));
      }
   }
}
