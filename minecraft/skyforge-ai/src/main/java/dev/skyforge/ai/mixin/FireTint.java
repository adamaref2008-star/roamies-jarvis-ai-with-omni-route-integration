package dev.skyforge.ai.mixin;

import dev.skyforge.ai.arms.Fires;
import dev.skyforge.net.BeamPayload;
import dev.skyforge.power.PowerSystem;
import net.minecraft.network.protocol.common.custom.CustomPacketPayload;
import net.minecraft.server.level.ServerPlayer;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.ModifyVariable;

/** A shot leaves in the colour picked for that fire. */
@Mixin(value = PowerSystem.class, remap = false)
public abstract class FireTint {
   @ModifyVariable(method = "broadcast", at = @At("HEAD"), argsOnly = true)
   private static CustomPacketPayload ai$tint(CustomPacketPayload payload, ServerPlayer p) {
      return payload instanceof BeamPayload b ? Fires.tint(p, b) : payload;
   }
}
