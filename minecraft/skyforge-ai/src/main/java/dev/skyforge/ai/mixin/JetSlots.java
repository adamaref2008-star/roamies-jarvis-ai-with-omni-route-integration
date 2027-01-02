package dev.skyforge.ai.mixin;

import dev.skyforge.ai.heart.Heart;
import dev.skyforge.ai.heart.Jets;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.SuitArmorItem;
import dev.skyforge.suit.SuitHelper;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.item.ItemStack;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/** Jets in the Curios slots count as worn, and run on the core in the heart slot. So do jets in the armour slots that hold no core. */
@Mixin(value = SuitHelper.class, remap = false)
public abstract class JetSlots {
   @Inject(method = "worn", at = @At("RETURN"), cancellable = true)
   private static void ai$worn(LivingEntity e, EquipmentSlot slot, CallbackInfoReturnable<Suit> cir) {
      if (cir.getReturnValue() == null && Jets.sides(e, slot) != 0) {
         cir.setReturnValue(Suit.RIG);
      }
   }

   @Inject(method = "sides(Lnet/minecraft/world/entity/LivingEntity;Lnet/minecraft/world/entity/EquipmentSlot;)I", at = @At("HEAD"), cancellable = true)
   private static void ai$sides(LivingEntity e, EquipmentSlot slot, CallbackInfoReturnable<Integer> cir) {
      if (!(e.getItemBySlot(slot).getItem() instanceof SuitArmorItem)) {
         int n = Jets.sides(e, slot);
         if (n != 0) {
            cir.setReturnValue(n);
         }
      }
   }

   @Inject(method = "core(Lnet/minecraft/world/entity/LivingEntity;)I", at = @At("RETURN"), cancellable = true)
   private static void ai$core(LivingEntity e, CallbackInfoReturnable<Integer> cir) {
      if (cir.getReturnValue() == 0 && SuitHelper.active(e) == Suit.RIG) {
         cir.setReturnValue(Jets.tier(e));
      }
   }

   @Inject(method = "socket", at = @At("HEAD"), cancellable = true)
   private static void ai$socket(LivingEntity e, CallbackInfoReturnable<ItemStack> cir) {
      if (Jets.only(e)) {
         cir.setReturnValue(Heart.get(e));
      }
   }
}
