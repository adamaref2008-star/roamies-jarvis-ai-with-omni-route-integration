package dev.skyforge.ai.mixin;

import dev.skyforge.ai.forge.Forge;
import dev.skyforge.client.SuitModel;
import dev.skyforge.suit.Suit;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.ModifyVariable;

@Mixin(value = SuitModel.class, remap = false)
public abstract class SuitShape {
   @ModifyVariable(method = {"engineDepth", "shape"}, at = @At("HEAD"), argsOnly = true)
   private static Suit ai$base(Suit suit) {
      return Forge.base(suit);
   }

   /** Remembers whose body is being built, because from here on it goes by the name of the stock suit. */
   @org.spongepowered.asm.mixin.Unique
   private static String ai$art = "";

   @ModifyVariable(method = "create", at = @At("HEAD"), argsOnly = true)
   private static Suit ai$body(Suit suit) {
      dev.skyforge.ai.forge.Blueprint b = Forge.of(suit);
      ai$art = b == null ? "" : b.art;
      return Forge.base(suit);
   }

   @org.spongepowered.asm.mixin.injection.Inject(method = "create", at = @At("RETURN"))
   private static void ai$dress(Suit suit, net.minecraft.world.entity.EquipmentSlot slot, org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable<SuitModel> cir) {
      cir.getReturnValue().young = false;                        // a model counts as a child until something wears it
      if (suit == Suit.RIG) {
         dev.skyforge.ai.forge.JetKit.dress(cir.getReturnValue(), slot, lights(suit));
      } else if (suit.nano()) {
         dev.skyforge.ai.forge.NanoBody.dress(cir.getReturnValue(), suit, slot, ai$art);
      } else {
         dev.skyforge.ai.forge.Detail.dress(cir.getReturnValue(), suit.id, slot, lights(suit), shape(suit));
      }
   }

   @org.spongepowered.asm.mixin.Shadow
   private static dev.skyforge.client.HardSurface.Lights lights(Suit suit) {
      return null;
   }

   @org.spongepowered.asm.mixin.Shadow
   public static float shape(Suit suit) {
      return 0;
   }

   /** Nano suits are square blocks: no curves in the body and no rounded edges. */
   @org.spongepowered.asm.mixin.injection.Inject(method = "shape", at = @At("HEAD"), cancellable = true)
   private static void ai$square(Suit suit, org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable<Float> cir) {
      if (suit.nano()) {
         cir.setReturnValue(0F);
      }
   }

   @org.spongepowered.asm.mixin.injection.Redirect(method = "create", at = @At(value = "INVOKE", target = "Ldev/skyforge/client/HardSurface;apply(Lnet/minecraft/client/model/geom/ModelPart;Ldev/skyforge/client/HardSurface$Profile;Ldev/skyforge/client/HardSurface$Lights;Z)V"))
   private static void ai$plain(net.minecraft.client.model.geom.ModelPart part, dev.skyforge.client.HardSurface.Profile curve, dev.skyforge.client.HardSurface.Lights lights, boolean round) {
      if (!round) {
         dev.skyforge.client.HardSurface.apply(part, curve, lights, false);
      }
   }
}
