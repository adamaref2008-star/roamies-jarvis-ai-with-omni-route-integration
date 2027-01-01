package dev.skyforge.ai.mixin;

import dev.skyforge.deploy.NovaSeedItem;
import dev.skyforge.power.PowerSystem;
import dev.skyforge.registry.ModContent;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.SuitHelper;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.item.ItemStack;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Constant;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.ModifyConstant;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/** Folding works for a nano suit that was put on piece by piece as well, as long as there is an empty reactor to fold it into. */
@Mixin(value = NovaSeedItem.class, remap = false)
public abstract class Reactor {
   @Inject(method = "toggle", at = @At("HEAD"), cancellable = true)
   private static void ai$fold(ServerPlayer p, CallbackInfoReturnable<Boolean> cir) {
      ItemStack chest = p.getItemBySlot(EquipmentSlot.CHEST);
      Suit suit = SuitHelper.worn(p, EquipmentSlot.CHEST);
      if (chest.getItem() instanceof NovaSeedItem || suit == null || !suit.nano()) {
         return;
      }
      if (PowerSystem.data(p).flying) {
         PowerSystem.message(p, "Land first, then hold the nano key");
         cir.setReturnValue(false);
         return;
      }
      if (dev.skyforge.ai.heart.Heart.waiting(p)) {
         cir.setReturnValue(dev.skyforge.ai.heart.Heart.fold(p, suit));
         return;
      }
      if (chest.has(ModContent.FROM_REACTOR.get())) {
         return;
      }
      for (int i = 0; i < p.getInventory().getContainerSize(); i++) {
         ItemStack k = p.getInventory().getItem(i);
         if (k.getItem() instanceof NovaSeedItem && NovaSeedItem.contents(k).isEmpty()) {
            k.shrink(1);
            chest.set(ModContent.FROM_REACTOR.get(), true);
            return;
         }
      }
      PowerSystem.message(p, "You need an empty Nano Reactor to fold this suit into");
      cir.setReturnValue(false);
   }

   @Inject(method = "toggle", at = @At("RETURN"))
   private static void ai$home(ServerPlayer p, CallbackInfoReturnable<Boolean> cir) {
      if (cir.getReturnValue()) {
         dev.skyforge.ai.heart.Heart.home(p);
      }
   }

   @ModifyConstant(method = "appendHoverText", constant = @Constant(stringValue = "Wear it on your chest, then press the nano key"))
   private String ai$how(String old) {
      return "Put it in your heart slot. X suits up, holding R folds the suit away";
   }
}
