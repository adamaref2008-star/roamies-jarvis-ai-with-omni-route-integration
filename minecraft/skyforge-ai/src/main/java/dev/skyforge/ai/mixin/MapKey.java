package dev.skyforge.ai.mixin;

import dev.skyforge.ai.view.StarMap;
import dev.skyforge.client.ClientSetup;
import dev.skyforge.compat.Compat;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.world.level.Level;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.ModifyArg;
import org.spongepowered.asm.mixin.injection.Redirect;

/** The navigation key opens the star map anywhere, not only in orbit. */
@Mixin(value = ClientSetup.class, remap = false)
public abstract class MapKey {
   @Redirect(method = "clientTick", at = @At(value = "INVOKE", target = "Ldev/skyforge/compat/Space;isOrbit(Lnet/minecraft/world/level/Level;)Z"))
   private static boolean ai$anywhere(Level level) {
      if (!Compat.adAstra()) {
         dev.skyforge.ai.Link.show("The star map needs the Ad Astra mod.");
      }
      return Compat.adAstra();
   }

   @ModifyArg(method = "clientTick", at = @At(value = "INVOKE", target = "Lnet/minecraft/client/Minecraft;setScreen(Lnet/minecraft/client/gui/screens/Screen;)V"))
   private static Screen ai$map(Screen old) {
      return old instanceof dev.skyforge.client.NavigationScreen ? new StarMap() : old;
   }
}
