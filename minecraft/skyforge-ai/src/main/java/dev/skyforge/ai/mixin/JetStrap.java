package dev.skyforge.ai.mixin;

import dev.skyforge.ai.heart.Jets;
import dev.skyforge.suit.ScrapThrusterItem;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.item.ItemStack;
import org.spongepowered.asm.mixin.Final;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/** Using a jet glove or boot straps it into its Curios slot. */
@Mixin(value = ScrapThrusterItem.class, remap = false)
public abstract class JetStrap {
   @Shadow
   @Final
   private EquipmentSlot slot;

   @Inject(method = "strapOn", at = @At("HEAD"), cancellable = true)
   private void ai$strap(ServerPlayer p, ItemStack held, CallbackInfo ci) {
      if (Jets.strap(p, held, slot)) {
         ci.cancel();
      } else if (Jets.only(p)) {
         dev.skyforge.power.PowerSystem.message(p, "You already have that one on");
         ci.cancel();
      }
   }
}
