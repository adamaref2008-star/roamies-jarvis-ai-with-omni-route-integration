package dev.skyforge.ai.mixin;

import dev.skyforge.ai.view.Visor;
import dev.skyforge.client.Hud;
import net.minecraft.client.DeltaTracker;
import net.minecraft.client.gui.GuiGraphics;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/** With a working helmet on, the view from inside it is {@link Visor}; everything else stays as it was. */
@Mixin(value = Hud.class, remap = false)
public abstract class HudView {
   @Inject(method = "render", at = @At("HEAD"), cancellable = true)
   private static void ai$inside(GuiGraphics g, DeltaTracker delta, CallbackInfo ci) {
      if (Visor.draw(g, delta) || dev.skyforge.ai.view.SmallHud.draw(g)) {
         ci.cancel();
      }
   }
}
