package dev.skyforge.ai.mixin;

import dev.skyforge.ai.forge.Forge;
import dev.skyforge.ai.forge.ForgeClient;
import dev.skyforge.ai.view.Ink;
import dev.skyforge.ai.view.Sleek;
import dev.skyforge.client.ClientState;
import dev.skyforge.client.WorkshopScreen;
import dev.skyforge.suit.Suit;
import java.util.Arrays;
import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.client.gui.components.Button;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.gui.screens.inventory.InventoryScreen;
import net.minecraft.network.chat.Component;
import net.minecraft.world.entity.decoration.ArmorStand;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.Unique;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.Redirect;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/** The workshop's own list has room for the stock suits only; designed ones have their own screen. It wears the look of the others. */
@Mixin(value = WorkshopScreen.class, remap = false)
public abstract class WorkshopList extends Screen {
   @Unique
   private static final int ai$BLUE = 0xFF4FE8FF;
   @Shadow
   private Suit selected;
   @Shadow
   private ArmorStand preview;

   private WorkshopList() {
      super(Component.empty());
   }

   @Unique
   private int ai$left() {
      return (width - 360) / 2;
   }

   @Unique
   private int ai$top() {
      return (height - 226) / 2;
   }

   @Redirect(method = "init", at = @At(value = "INVOKE", target = "Ldev/skyforge/suit/Suit;values()[Ldev/skyforge/suit/Suit;"))
   private Suit[] ai$stock() {
      return Arrays.stream(Suit.values()).filter(s -> Forge.slot(s) < 0).toArray(Suit[]::new);
   }

   /** The rows of the list are 13 high and 14 apart: a little closer together and all of them fit. */
   @Inject(method = "button(Ljava/lang/String;IIIILjava/lang/Runnable;)Lnet/minecraft/client/gui/components/Button;", at = @At("HEAD"), cancellable = true)
   private void ai$sleek(String text, int x, int y, int w, int h, Runnable action, CallbackInfoReturnable<Button> done) {
      boolean row = h == 13;
      Sleek b = Sleek.of(text, ai$left() + x, ai$top() + (row ? 20 + (y - 22) / 14 * 13 : y), w, row ? 12 : h, k -> action.run());
      if (row) {
         b.left().on(() -> selected.displayName.equals(text));
      } else if (text.equals("Assemble")) {
         b.strong();
      }
      done.setReturnValue(addRenderableWidget(b));
   }

   @Inject(method = "init", at = @At("TAIL"))
   private void ai$door(CallbackInfo ci) {
      addRenderableWidget(Sleek.of("The Forge", ai$left() + 238, ai$top() + 186, 116, 16, b -> ForgeClient.open()));
   }

   @Inject(method = "renderBg", at = @At("HEAD"), cancellable = true)
   private void ai$glass(GuiGraphics g, float partial, int mx, int my, CallbackInfo ci) {
      int x = ai$left(), y = ai$top();
      Sleek.tint = ai$BLUE;
      Sleek.panel(g, x, y - 2, 360, 234, ai$BLUE);
      g.fillGradient(x + 103, y + 16, x + 233, y + 154, 0x08FFFFFF, Ink.fade(ai$BLUE, 0.16F));
      g.fill(x + 103, y + 153, x + 233, y + 154, Ink.fade(ai$BLUE, 0.6F));
      if (preview != null) {
         InventoryScreen.renderEntityInInventoryFollowsMouse(g, x + 103, y + 28, x + 171, y + 152, 50, 0.0625F, mx, my, preview);
      }
      if (ClientState.status.hangar().isEmpty()) {
         g.drawWordWrap(font, Component.literal("No suits stored yet. Wear one and press Store."), x + 238, y + 38, 112, 0xFF7C8796);
      }
      ci.cancel();
   }
}
