package dev.skyforge.ai.mixin;

import dev.skyforge.ai.forge.Forge;
import dev.skyforge.ai.forge.ForgeClient;
import dev.skyforge.client.WorkshopScreen;
import dev.skyforge.suit.Suit;
import java.util.Arrays;
import net.minecraft.client.gui.components.Button;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.network.chat.Component;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.Redirect;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/** The workshop's own list has room for the stock suits only; designed ones have their own screen. */
@Mixin(value = WorkshopScreen.class, remap = false)
public abstract class WorkshopList extends Screen {
   private WorkshopList() {
      super(Component.empty());
   }

   @Redirect(method = "init", at = @At(value = "INVOKE", target = "Ldev/skyforge/suit/Suit;values()[Ldev/skyforge/suit/Suit;"))
   private Suit[] ai$stock() {
      return Arrays.stream(Suit.values()).filter(s -> Forge.slot(s) < 0).toArray(Suit[]::new);
   }

   @Inject(method = "init", at = @At("TAIL"))
   private void ai$door(CallbackInfo ci) {
      addRenderableWidget(Button.builder(Component.literal("The Forge"), b -> ForgeClient.open())
         .bounds((width - 360) / 2 + 238, (height - 226) / 2 + 186, 116, 16).build());
   }
}
