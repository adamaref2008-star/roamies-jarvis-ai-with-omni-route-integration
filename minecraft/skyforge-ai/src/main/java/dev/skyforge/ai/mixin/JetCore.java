package dev.skyforge.ai.mixin;

import dev.skyforge.ai.heart.Heart;
import dev.skyforge.ai.heart.Jets;
import dev.skyforge.power.CoreItem;
import dev.skyforge.power.PowerSystem;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.item.ItemStack;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/** With only jets on, a core goes into the heart: that is what runs them. */
@Mixin(value = CoreItem.class, remap = false)
public abstract class JetCore {
   @Inject(method = "install", at = @At("HEAD"), cancellable = true)
   private static void ai$heart(ServerPlayer p, ItemStack held, CallbackInfoReturnable<Boolean> cir) {
      if (!Jets.only(p)) {
         return;
      }
      if (Heart.get(p).isEmpty() && held.getItem() instanceof CoreItem && Heart.set(p, held.copyWithCount(1))) {
         held.consume(1, p);
         PowerSystem.message(p, "Core in your heart slot, jets powered");
         cir.setReturnValue(true);
      } else {
         PowerSystem.message(p, "Your heart slot already holds a core");
         cir.setReturnValue(false);
      }
   }
}
