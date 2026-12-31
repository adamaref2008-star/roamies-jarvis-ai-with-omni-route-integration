package dev.skyforge.ai.mixin;

import dev.skyforge.ai.space.Voyage;
import dev.skyforge.compat.AdAstraCompat;
import net.minecraft.resources.ResourceKey;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.level.Level;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Redirect;

/** Flying out of the top of the sky asks where to, on Ad Astra's own planet screen, instead of going straight into orbit. */
@Mixin(value = AdAstraCompat.class, remap = false)
public abstract class SkyMenu {
   @Shadow
   private static void travel(ServerPlayer p, ResourceKey<Level> dimension, String message) {
      throw new AssertionError();
   }

   @Redirect(method = "tick", at = @At(value = "INVOKE", target = "Ldev/skyforge/compat/AdAstraCompat;travel(Lnet/minecraft/server/level/ServerPlayer;Lnet/minecraft/resources/ResourceKey;Ljava/lang/String;)V"))
   private static void ai$ask(ServerPlayer p, ResourceKey<Level> dimension, String message) {
      if (Voyage.leaves(p)) {
         travel(p, dimension, message);
      }
   }
}
