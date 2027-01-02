package dev.skyforge.ai.mixin;

import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;
import dev.skyforge.ai.forge.Blueprint;
import dev.skyforge.ai.forge.Forge;
import dev.skyforge.ai.forge.ScratchModel;
import dev.skyforge.ai.forge.Skins;
import dev.skyforge.client.SuitModel;
import dev.skyforge.client.SuitRender;
import dev.skyforge.suit.Suit;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.entity.LivingEntity;

@Mixin(value = SuitRender.class, remap = false)
public abstract class SuitLook {
   @Inject(method = "model", at = @At("HEAD"), cancellable = true)
   private static void ai$model(Suit suit, EquipmentSlot slot, LivingEntity wearer, CallbackInfoReturnable<SuitModel> cir) {
      if (Forge.slot(suit) >= 0) {
         Skins.slot = slot;
         Blueprint b = Forge.of(suit);
         if (b != null && !b.art.isEmpty()) {
            return;                                // a nano suit with parts of its own is built and posed like the stock ones
         }
         SuitModel own = ScratchModel.of(suit, slot, wearer);
         cir.setReturnValue(own != null ? own : SuitRender.model(b == null ? Suit.VANGUARD : b.from(slot), slot, wearer));
      }
   }

   @Inject(method = "model", at = @At("RETURN"))
   private static void ai$fit(Suit suit, EquipmentSlot slot, LivingEntity wearer, CallbackInfoReturnable<SuitModel> cir) {
      if (suit == Suit.RIG) {
         dev.skyforge.ai.forge.JetKit.fit(cir.getReturnValue(), wearer, slot);
      }
   }

   @Inject(method = "glowColor", at = @At("HEAD"), cancellable = true)
   private static void ai$glow(Suit suit, CallbackInfoReturnable<Integer> cir) {
      Blueprint b = Forge.of(suit);
      if (b != null) {
         cir.setReturnValue(b.glow);
      }
   }
}
