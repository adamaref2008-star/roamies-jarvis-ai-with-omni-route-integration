package dev.skyforge.ai.mixin;

import dev.skyforge.client.SuitModel;
import net.minecraft.client.model.geom.ModelPart;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/** Plain square hands. */
@Mixin(value = SuitModel.class, remap = false)
public abstract class NoFingers {
   @Shadow private ModelPart rightFingers;
   @Shadow private ModelPart leftFingers;

   @Inject(method = {"articulate", "showOnly"}, at = @At("TAIL"))
   private void ai$hands(CallbackInfo ci) {
      if (rightFingers != null) {
         rightFingers.visible = leftFingers.visible = false;
      }
   }
}
