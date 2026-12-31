package dev.skyforge.ai.mixin;

import dev.skyforge.ai.forge.Blueprint;
import dev.skyforge.ai.forge.Forge;
import dev.skyforge.ai.motion.SuitUp;
import dev.skyforge.deploy.Hangar;
import dev.skyforge.power.SuitData;
import dev.skyforge.suit.DeployStyle;
import net.minecraft.server.level.ServerPlayer;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Constant;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.ModifyConstant;
import org.spongepowered.asm.mixin.injection.ModifyVariable;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/** A machine takes its time over each piece, long enough to see the plates go in, and does nano suits too. */
@Mixin(value = Hangar.class, remap = false)
public abstract class Assembly {
   /** The flagship's plates come wherever its wearer stands. In an emergency it just hurries. */
   @Inject(method = "tick", at = @At("HEAD"))
   private static void ai$anywhere(ServerPlayer p, SuitData d, CallbackInfo ci) {
      if (d.deploying != null && d.deployTick == 0 && !d.onCradle && p.getHealth() > 7) {
         Blueprint b = Forge.of(d.deploying.suit);
         d.onCradle = b != null && b.flagship;
      }
   }

   /** A core in the heart slot reaches the hangar as well as a beacon does. */
   @Inject(method = "canAccess", at = @At("HEAD"), cancellable = true)
   private static void ai$heart(ServerPlayer p, dev.skyforge.suit.Suit suit, org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable<Boolean> cir) {
      if (!dev.skyforge.ai.heart.Heart.get(p).isEmpty()) {
         cir.setReturnValue(true);
      }
   }

   @ModifyConstant(method = "tick", constant = @Constant(intValue = 26))
   private static int ai$gap(int old) {
      return SuitUp.GAP;
   }

   @ModifyConstant(method = "tick", constant = @Constant(intValue = 20))
   private static int ai$travel(int old) {
      return SuitUp.TRAVEL;
   }

   @ModifyVariable(method = "tick", at = @At("STORE"), ordinal = 0)
   private static DeployStyle ai$style(DeployStyle style, ServerPlayer p, SuitData d) {
      return d.onCradle && style == DeployStyle.NANO ? DeployStyle.SEQUENCE : style;
   }
}
